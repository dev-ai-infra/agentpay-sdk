# Copyright (c) 2026 AgentPay SDK & Agentic Payments Authors
# Distributed under the terms of the MIT License.

from decimal import Decimal
import time
from typing import Any, Dict, Optional
import pytest

from agentpay.client_402 import (
    AgentPayClient,
    GuardrailRejectedError,
    OutgoingIntentRequest,
    RateLimitExceededError,
)

pytestmark = pytest.mark.e2e


def _load_sphere1_symbols() -> Dict[str, Any]:
    agentic_payments = pytest.importorskip("agentic_payments")
    from agentic_payments.liquidity import LiquidityConfig, LiquidityPremiumEngine
    from agentic_payments.pipeline import (
        DEFAULT_BUILDER_CODE,
        GuardConfig,
        PaymentIntent,
        PaymentIntentPipeline,
        PipelineError,
    )
    from agentic_payments.subscriptions import (
        SubscriptionManager,
        TIER_COMMUNITY,
        TIER_ENTERPRISE,
    )

    _ = agentic_payments
    return {
        "LiquidityConfig": LiquidityConfig,
        "LiquidityPremiumEngine": LiquidityPremiumEngine,
        "DEFAULT_BUILDER_CODE": DEFAULT_BUILDER_CODE,
        "GuardConfig": GuardConfig,
        "PaymentIntent": PaymentIntent,
        "PaymentIntentPipeline": PaymentIntentPipeline,
        "PipelineError": PipelineError,
        "SubscriptionManager": SubscriptionManager,
        "TIER_COMMUNITY": TIER_COMMUNITY,
        "TIER_ENTERPRISE": TIER_ENTERPRISE,
    }


class SphereBridgeTransport:
    """E2E bridge connecting AgentPayClient (Sphere #2) with PaymentIntentPipeline (Sphere #1)."""

    def __init__(self, pipeline: Any, payment_intent_cls: Any, pipeline_error_cls: Any) -> None:
        self.pipeline = pipeline
        self._payment_intent_cls = payment_intent_cls
        self._pipeline_error_cls = pipeline_error_cls
        self._settled_intents: Dict[str, str] = {}
        self.transport_calls: int = 0

    def __call__(
        self,
        req: OutgoingIntentRequest,
        payment_proof: Optional[str],
    ) -> Dict[str, object]:
        self.transport_calls += 1
        intent = self._payment_intent_cls(
            intent_id=req.intent_id,
            amount_usdc=req.amount_usdc,
            recipient=req.recipient,
            builder_code=req.builder_code,
            api_key=req.api_key,
            instant_settlement=req.instant_settlement,
            session_key_authorized=req.session_key_authorized,
            metadata=req.metadata,
        )

        # First leg: validate subscriptions & guardrails, return 402 payment challenge
        if payment_proof is None and req.intent_id not in self._settled_intents:
            try:
                quote = self.pipeline.process(intent)
            except self._pipeline_error_cls as exc:
                return {
                    "status_code": exc.status_code,
                    "payload": exc.to_402_payload(),
                }
            return {
                "status_code": 402,
                "challenge": quote.to_402_challenge_or_receipt(),
            }

        # Second leg: validate proof and settle through Sphere #1 pipeline
        if payment_proof is not None and not payment_proof.startswith("x-payment:v1;"):
            return {
                "status_code": 400,
                "payload": {
                    "error_code": "INVALID_PAYMENT_PROOF",
                    "message": "Malformed X-Payment proof header.",
                },
            }

        try:
            receipt = self.pipeline.process(intent)
        except self._pipeline_error_cls as exc:
            return {
                "status_code": exc.status_code,
                "payload": exc.to_402_payload(),
            }

        if payment_proof is not None:
            self._settled_intents[req.intent_id] = payment_proof

        return {
            "status_code": 200,
            "payload": receipt.to_402_challenge_or_receipt(),
        }


def _make_e2e_env(
    max_amount: Decimal = Decimal("500.00"),
) -> tuple[Any, SphereBridgeTransport, str]:
    s1 = _load_sphere1_symbols()
    subs = s1["SubscriptionManager"](default_tier=s1["TIER_COMMUNITY"])
    subs.register_api_key("sk_enterprise_01", s1["TIER_ENTERPRISE"])

    allowed_recipient = "0xRec1p1ent0000000000000000000000000000001"
    guard = s1["GuardConfig"](
        max_amount_per_tx=max_amount,
        allowed_recipients={allowed_recipient},
        required_builder_code=s1["DEFAULT_BUILDER_CODE"],
    )
    liquidity = s1["LiquidityPremiumEngine"](
        s1["LiquidityConfig"](
            premium_rate=Decimal("0.001"),  # 0.10%
            min_premium_usdc=Decimal("0.0005"),
            max_premium_usdc=Decimal("1.0000"),
        )
    )
    pipeline = s1["PaymentIntentPipeline"](
        subscription_manager=subs,
        guard_config=guard,
        liquidity_engine=liquidity,
    )
    bridge = SphereBridgeTransport(
        pipeline=pipeline,
        payment_intent_cls=s1["PaymentIntent"],
        pipeline_error_cls=s1["PipelineError"],
    )
    return pipeline, bridge, allowed_recipient


def test_scenario_1_base_community_402_flow_with_025_fee():
    _, bridge, recipient = _make_e2e_env()
    client = AgentPayClient(transport=bridge)

    req = OutgoingIntentRequest(
        intent_id="pi_s1_001",
        amount_usdc="100.00",
        recipient=recipient,
        builder_code="0xbc46z84t",
        api_key=None,
        instant_settlement=False,
        session_key_authorized=False,
    )

    receipt = client.send_payment_intent(req)

    assert bridge.transport_calls == 2
    assert receipt["intent_id"] == "pi_s1_001"
    assert receipt["builder_code"] in {"0xbc46z84t", "bc_jt46z84t"}
    assert receipt["tier"] == "community"
    assert receipt["amounts"]["fee_025_usdc"] == "0.250000"
    assert receipt["amounts"]["recipient_usdc"] == "99.750000"
    assert receipt["amounts"]["liquidity_premium_usdc"] == "0.000000"
    assert receipt["amounts"]["total_usdc"] == "100.000000"
    assert "total_usdc=100.000000" in receipt["payment_proof"]
    assert any(
        code in receipt["payment_proof"]
        for code in ("builder=bc_jt46z84t", "builder=0xbc46z84t")
    )


def test_scenario_2_instant_settlement_with_session_key_liquidity_premium():
    _, bridge, recipient = _make_e2e_env()
    client = AgentPayClient(transport=bridge, api_key="sk_enterprise_01")

    req = OutgoingIntentRequest(
        intent_id="pi_s2_001",
        amount_usdc="25.00",
        recipient=recipient,
        builder_code="0xbc46z84t",
        instant_settlement=True,
        session_key_authorized=True,
    )

    receipt = client.send_payment_intent(req)

    assert bridge.transport_calls == 2
    assert receipt["zero_latency"] is True
    assert receipt["amounts"]["fee_025_usdc"] == "0.062500"
    assert receipt["amounts"]["liquidity_premium_usdc"] == "0.025000"
    assert receipt["amounts"]["total_usdc"] == "25.025000"
    assert "total_usdc=25.025000" in receipt["payment_proof"]
    assert "zero_latency=1" in receipt["payment_proof"]


def test_scenario_3_enterprise_vs_community_rps_429_no_retry_loop():
    _, ent_bridge, recipient = _make_e2e_env()

    ent_client = AgentPayClient(transport=ent_bridge, api_key="sk_enterprise_01")
    for i in range(5):
        res = ent_client.send_payment_intent(
            OutgoingIntentRequest(
                intent_id=f"pi_s3_ent_{i}",
                amount_usdc="5.00",
                recipient=recipient,
                builder_code="0xbc46z84t",
            )
        )
        assert res["tier"] == "enterprise"

    time.sleep(1.05)
    _, comm_bridge, comm_recipient = _make_e2e_env()
    comm_client = AgentPayClient(transport=comm_bridge, api_key=None)

    comm_client.send_payment_intent(
        OutgoingIntentRequest(
            intent_id="pi_s3_comm_0",
            amount_usdc="5.00",
            recipient=comm_recipient,
            builder_code="0xbc46z84t",
        )
    )

    calls_before_429 = comm_bridge.transport_calls
    with pytest.raises(RateLimitExceededError) as exc_info:
        comm_client.send_payment_intent(
            OutgoingIntentRequest(
                intent_id="pi_s3_comm_overflow",
                amount_usdc="5.00",
                recipient=comm_recipient,
                builder_code="0xbc46z84t",
            )
        )

    assert exc_info.value.status_code == 429
    assert exc_info.value.error_code == "RATE_LIMIT_EXCEEDED"
    assert comm_bridge.transport_calls == calls_before_429 + 1


def test_scenario_4_guard_config_and_builder_code_400_403_no_retry():
    _, bridge, valid_recipient = _make_e2e_env(max_amount=Decimal("200.00"))
    client = AgentPayClient(transport=bridge, api_key="sk_enterprise_01")

    calls_before = bridge.transport_calls
    with pytest.raises(GuardrailRejectedError) as exc_amt:
        client.send_payment_intent(
            OutgoingIntentRequest(
                intent_id="pi_s4_amt",
                amount_usdc="200.01",
                recipient=valid_recipient,
                builder_code="0xbc46z84t",
            )
        )
    assert exc_amt.value.status_code == 400
    assert exc_amt.value.error_code == "MAX_AMOUNT_EXCEEDED"
    assert bridge.transport_calls == calls_before + 1

    calls_before = bridge.transport_calls
    with pytest.raises(GuardrailRejectedError) as exc_rec:
        client.send_payment_intent(
            OutgoingIntentRequest(
                intent_id="pi_s4_rec",
                amount_usdc="10.00",
                recipient="0xUnlisted00000000000000000000000000000000",
                builder_code="0xbc46z84t",
            )
        )
    assert exc_rec.value.status_code == 403
    assert exc_rec.value.error_code == "RECIPIENT_NOT_ALLOWED"
    assert bridge.transport_calls == calls_before + 1

    calls_before = bridge.transport_calls
    with pytest.raises(GuardrailRejectedError) as exc_bc:
        client.send_payment_intent(
            OutgoingIntentRequest(
                intent_id="pi_s4_bc",
                amount_usdc="10.00",
                recipient=valid_recipient,
                builder_code="0xinvalid",
            )
        )
    assert exc_bc.value.status_code == 400
    assert bridge.transport_calls == calls_before + 1
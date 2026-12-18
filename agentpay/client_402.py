# Copyright (c) 2026 AgentPay SDK Authors
# Distributed under the terms of the MIT License.

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Callable, Dict, Optional

USDC_QUANT = Decimal("0.000001")
REQUIRED_BUILDER_CODE = "0xbc46z84t"
ALLOWED_BUILDER_CODES = frozenset({"0xbc46z84t", "bc_jt46z84t"})
NON_RETRYABLE_STATUSES = frozenset({400, 403, 429})


class AgentPaySDKError(Exception):
    """Base typed exception for AgentPayClient errors."""

    def __init__(
        self,
        message: str,
        status_code: int,
        error_code: str = "SDK_ERROR",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.details = details or {}


class GuardrailRejectedError(AgentPaySDKError):
    """Raised on 400/403 GuardConfig or builder code rejection (never retried)."""


class RateLimitExceededError(AgentPaySDKError):
    """Raised on 429 RPS subscription limit violation (never retried)."""


class PaymentChallengeError(AgentPaySDKError):
    """Raised when a 402 challenge payload is malformed or inconsistent."""


@dataclass(frozen=True)
class PaymentChallenge:
    """Parsed 402 payment challenge with exact 6-decimal USDC amounts."""

    intent_id: str
    builder_code: str
    tier: str
    recipient: str
    treasury: str
    relayer: str
    recipient_usdc: Decimal
    fee_025_usdc: Decimal
    liquidity_premium_usdc: Decimal
    total_usdc: Decimal
    zero_latency: bool

    @classmethod
    def from_payload(cls, payload: Dict[str, Any]) -> "PaymentChallenge":
        try:
            amounts = payload["amounts"]
            destinations = payload["destinations"]

            intent_id = str(payload["intent_id"])
            builder_code = str(payload["builder_code"])
            tier = str(payload.get("tier", "community"))

            recipient = str(destinations["recipient"])
            treasury = str(destinations["treasury"])
            relayer = str(destinations["relayer"])

            recipient_usdc = _to_usdc(amounts["recipient_usdc"])
            fee_025_usdc = _to_usdc(amounts["fee_025_usdc"])
            liquidity_premium_usdc = _to_usdc(amounts["liquidity_premium_usdc"])
            total_usdc = _to_usdc(amounts["total_usdc"])
            zero_latency = bool(payload.get("zero_latency", False))
        except (KeyError, TypeError, InvalidOperation) as exc:
            raise PaymentChallengeError(
                f"Invalid 402 challenge structure: {exc}",
                status_code=402,
                error_code="INVALID_402_CHALLENGE",
            ) from exc

        if builder_code not in ALLOWED_BUILDER_CODES:
            raise GuardrailRejectedError(
                f"Invalid Base Builder Code in 402 challenge: '{builder_code}'.",
                status_code=403,
                error_code="INVALID_BUILDER_CODE",
                details={
                    "provided_builder_code": builder_code,
                    "required_builder_code": REQUIRED_BUILDER_CODE,
                },
            )

        return cls(
            intent_id=intent_id,
            builder_code=builder_code,
            tier=tier,
            recipient=recipient,
            treasury=treasury,
            relayer=relayer,
            recipient_usdc=recipient_usdc,
            fee_025_usdc=fee_025_usdc,
            liquidity_premium_usdc=liquidity_premium_usdc,
            total_usdc=total_usdc,
            zero_latency=zero_latency,
        )


@dataclass(frozen=True)
class OutgoingIntentRequest:
    """Request dispatched by AgentPayClient toward Sphere #1 gateway."""

    intent_id: str
    amount_usdc: Decimal | int | str
    recipient: str
    builder_code: str = REQUIRED_BUILDER_CODE
    api_key: Optional[str] = None
    instant_settlement: bool = False
    session_key_authorized: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)


ProofSigner = Callable[[PaymentChallenge, OutgoingIntentRequest], str]
TransportSender = Callable[[OutgoingIntentRequest, Optional[str]], Dict[str, Any]]


def _to_usdc(raw_value: Any) -> Decimal:
    return Decimal(str(raw_value)).quantize(USDC_QUANT, rounding=ROUND_HALF_UP)


def default_payment_proof_signer(
    challenge: PaymentChallenge,
    request: OutgoingIntentRequest,
) -> str:
    """Builds an X-Payment proof string carrying exact 6-decimal USDC total & builder code."""
    return (
        f"x-payment:v1;intent={challenge.intent_id};"
        f"total_usdc={challenge.total_usdc:.6f};"
        f"fee_025_usdc={challenge.fee_025_usdc:.6f};"
        f"liq_usdc={challenge.liquidity_premium_usdc:.6f};"
        f"builder={challenge.builder_code};"
        f"zero_latency={int(challenge.zero_latency)};"
        f"key={request.api_key or 'anon'}"
    )


class AgentPayClient:
    """Sphere #2 client implementing the 402 challenge -> payment proof -> retry loop."""

    def __init__(
        self,
        transport: TransportSender,
        signer: Optional[ProofSigner] = None,
        api_key: Optional[str] = None,
    ) -> None:
        self.transport = transport
        self.signer = signer or default_payment_proof_signer
        self.api_key = api_key

    def _raise_for_error_response(self, status_code: int, body: Dict[str, Any]) -> None:
        error_code = str(body.get("error_code", f"HTTP_{status_code}"))
        message = str(body.get("message", f"Gateway rejected request with status {status_code}"))
        details = dict(body.get("details") or {})

        if status_code == 429:
            raise RateLimitExceededError(
                message=message,
                status_code=429,
                error_code=error_code,
                details=details,
            )
        if status_code in (400, 403):
            raise GuardrailRejectedError(
                message=message,
                status_code=status_code,
                error_code=error_code,
                details=details,
            )
        raise AgentPaySDKError(
            message=message,
            status_code=status_code,
            error_code=error_code,
            details=details,
        )

    def send_payment_intent(self, request: OutgoingIntentRequest) -> Dict[str, Any]:
        effective_request = OutgoingIntentRequest(
            intent_id=request.intent_id,
            amount_usdc=request.amount_usdc,
            recipient=request.recipient,
            builder_code=request.builder_code,
            api_key=request.api_key if request.api_key is not None else self.api_key,
            instant_settlement=request.instant_settlement,
            session_key_authorized=request.session_key_authorized,
            metadata=dict(request.metadata),
        )

        first_response = self.transport(effective_request, None)
        first_status = int(first_response["status_code"])

        if first_status == 200:
            return dict(first_response["payload"])

        if first_status in NON_RETRYABLE_STATUSES:
            self._raise_for_error_response(first_status, first_response.get("payload", {}))

        if first_status != 402:
            self._raise_for_error_response(first_status, first_response.get("payload", {}))

        challenge_payload = first_response.get("challenge") or first_response.get("payload") or {}
        challenge = PaymentChallenge.from_payload(challenge_payload)

        headers_and_proof = {
            "X-Payment": self.signer(challenge, effective_request),
            "X-Builder-Code": challenge.builder_code,
            "X-Intent-Id": challenge.intent_id,
        }

        second_response = self.transport(effective_request, headers_and_proof["X-Payment"])
        second_status = int(second_response["status_code"])

        if second_status == 200:
            receipt = dict(second_response["payload"])
            receipt.setdefault("payment_proof", headers_and_proof["X-Payment"])
            return receipt

        if second_status in NON_RETRYABLE_STATUSES:
            self._raise_for_error_response(second_status, second_response.get("payload", {}))

        self._raise_for_error_response(second_status, second_response.get("payload", {}))
        return {}
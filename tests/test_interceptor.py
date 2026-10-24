# Copyright (c) 2026 AgentPay SDK Authors
# Distributed under the terms of the MIT License.

import pytest
import respx
import httpx
from agentpay import AgentPayClient, SessionKeyClientWrapper


@pytest.fixture
def client():
    # Initialize the key wrapper (with a test EVM private key)
    signer = SessionKeyClientWrapper(
        evm_private_key="0x0000000000000000000000000000000000000000000000000000000000000001"
    )
    return AgentPayClient(signer=signer, base_url="https://api.example.com")


@respx.mock
def test_402_payment_flow(client):
    # 1. The first request returns 402 with a payment challenge
    respx.get("https://api.example.com/data").mock(
        return_value=httpx.Response(
            402,
            headers={"X-Payment-Challenge": "sign-this-challenge-123"}
        )
    )

    # 2. The retry request after successful signing returns 200 OK
    respx.get("https://api.example.com/data").mock(
        return_value=httpx.Response(200, json={"status": "success", "data": "paid-content"})
    )

    # Execute the request through our client
    response = client.get("/data")

    # Verify that the request successfully passed the payment gateway
    assert response.status_code == 200
    assert response.json()["data"] == "paid-content"
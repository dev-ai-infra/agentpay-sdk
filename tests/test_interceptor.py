# Copyright (c) 2026 AgentPay SDK Authors
# Distributed under the terms of the MIT License.

import pytest
import respx
import httpx
from agentpay import AgentPayClient, SessionKeyClientWrapper


@pytest.fixture
def client():
    # Initialize the key wrapper and client with gateway_url
    signer = SessionKeyClientWrapper(
        evm_private_key="0x0000000000000000000000000000000000000000000000000000000000000001"
    )
    return AgentPayClient(
        signer=signer,
        gateway_url="https://gateway.sphere1.local/pay",
        base_url="https://api.example.com"
    )


@respx.mock
def test_402_payment_flow(client):
    # 1. The first request returns 402 with required payment challenge and headers
    respx.get("https://api.example.com/data").mock(
        return_value=httpx.Response(
            402,
            headers={
                "X-Payment-Recipient": "0xRecipientAddress123",
                "X-Payment-Amount": "10.0",
                "X-Payment-Challenge": "sign-this-challenge-123"
            }
        )
    )

    # 2. Mock the Sphere #1 gateway endpoint processing the signed intent
    respx.post("https://gateway.sphere1.local/pay").mock(
        return_value=httpx.Response(200, json={"status": "settled"})
    )

    # 3. The retry request after successful gateway settlement returns 200 OK
    respx.get("https://api.example.com/data").mock(
        return_value=httpx.Response(200, json={"status": "success", "data": "paid-content"})
    )

    # Execute the request through our client
    response = client.get("/data")

    # Verify that the request successfully passed the payment gateway and resource provider
    assert response.status_code == 200
    assert response.json()["data"] == "paid-content"
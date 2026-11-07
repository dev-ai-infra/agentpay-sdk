# Copyright (c) 2026 AgentPay SDK Authors
# Distributed under the terms of the MIT License.

import httpx
from typing import Optional
from agentpay.signer import SessionKeyClientWrapper


class PaymentRequiredError(Exception):
    """Raised when payment challenge headers are missing or processing fails."""
    pass


class AgentPayClient:
    """
    HTTP client wrapper that automatically intercepts 402 Payment Required
    responses, builds payment intents, signs them, and routes them through the gateway.
    """

    def __init__(
            self,
            signer: SessionKeyClientWrapper,
            gateway_url: str,
            base_url: Optional[str] = None,
            timeout: float = 30.0,
            **kwargs
    ):
        self.signer = signer
        self.gateway_url = gateway_url

        # Pass parameters directly to keep the static type analyzer fully satisfied
        if base_url:
            self.client = httpx.Client(base_url=base_url, timeout=timeout, **kwargs)
        else:
            self.client = httpx.Client(timeout=timeout, **kwargs)

    def request(self, method: str, url: str, **kwargs) -> httpx.Response:
        """Sends an HTTP request, handling the 402 Payment Required gateway flow."""
        response = self.client.request(method, url, **kwargs)

        if response.status_code == 402:
            # Extract payment challenge parameters from provider response headers
            recipient = response.headers.get("X-Payment-Recipient")
            amount_usdc = response.headers.get("X-Payment-Amount")
            challenge = response.headers.get("X-Payment-Challenge")

            if not challenge or not recipient or not amount_usdc:
                raise PaymentRequiredError("Received 402, but required payment challenge headers are missing.")

            # Construct PaymentIntent structure with Base Builder Code suffix
            payment_intent = {
                "recipient": recipient,
                "amountUSDC": amount_usdc,
                "data": "0xbc46z84t"  # Base ecosystem Builder Code suffix
            }

            # Sign the payment intent using the session key client
            signature = self.signer.evm.sign_message(challenge)

            # Build payload for the Sphere #1 gateway
            payload = {
                "intent": payment_intent,
                "challenge": challenge,
                "signature": signature
            }

            # Submit signed payment intent to the gateway
            gateway_response = httpx.post(self.gateway_url, json=payload)
            gateway_response.raise_for_status()

            # Re-issue original request following successful gateway settlement
            response = self.client.request(method, url, **kwargs)

        return response

    def get(self, url: str, **kwargs) -> httpx.Response:
        """Sends a GET request."""
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs) -> httpx.Response:
        """Sends a POST request."""
        return self.request("POST", url, **kwargs)

    def close(self) -> None:
        """Closes the underlying HTTP client."""
        self.client.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
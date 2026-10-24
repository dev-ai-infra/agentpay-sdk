# Copyright (c) 2026 AgentPay SDK Authors
# Distributed under the terms of the MIT License.

import httpx
from typing import Optional
from agentpay.signer import SessionKeyClientWrapper


class PaymentRequiredError(Exception):
    """Raised when payment challenge is missing or processing fails."""
    pass


class AgentPayClient:
    """
    HTTP client wrapper that automatically intercepts 402 Payment Required
    responses, signs the payment challenge, and retries the request.
    """

    def __init__(
            self,
            signer: SessionKeyClientWrapper,
            base_url: Optional[str] = None,
            timeout: float = 30.0,
            **kwargs
    ):
        self.signer = signer

        # Pass parameters directly to keep the static type analyzer fully satisfied
        if base_url:
            self.client = httpx.Client(base_url=base_url, timeout=timeout, **kwargs)
        else:
            self.client = httpx.Client(timeout=timeout, **kwargs)

    def request(self, method: str, url: str, **kwargs) -> httpx.Response:
        """Sends an HTTP request, handling 402 Payment Required flow."""
        response = self.client.request(method, url, **kwargs)

        if response.status_code == 402:
            # Extract the payment challenge from the server response header
            payment_challenge = response.headers.get("X-Payment-Challenge")

            if not payment_challenge:
                raise PaymentRequiredError("Received 402, but no X-Payment-Challenge header found.")

            # Sign the challenge using the session key (e.g., EVM)
            signature = self.signer.evm.sign_message(payment_challenge)

            # Add the payment header and retry the request
            headers = kwargs.get("headers", {})
            headers["X-Payment"] = signature
            kwargs["headers"] = headers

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
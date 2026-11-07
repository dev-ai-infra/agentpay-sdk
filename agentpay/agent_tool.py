# Copyright (c) 2026 AgentPay SDK Authors
# Distributed under the terms of the MIT License.

from typing import List, Optional
from pydantic import BaseModel, Field
from langchain_core.tools import tool
from agentpay import AgentPayClient


class GuardConfig(BaseModel):
    """Configuration schema for spending limits and authorized recipients."""
    dailyLimitUSDCSec: Optional[str] = Field(
        default=None,
        description="Daily spend limit (e.g. '150.0')"
    )
    whitelistedRecipients: List[str] = Field(
        default_factory=list,
        description="List of authorized recipient addresses"
    )


class PaymentIntent(BaseModel):
    """Payment intent structure required by the Sphere #1 payment middleware."""
    recipient: str = Field(..., description="Recipient address for funds transfer")
    amountUSDC: str = Field(..., description="Payment amount in USDC")
    data: Optional[str] = Field(
        default="0xbc46z84t",
        description="Payload containing mandatory Base ecosystem Builder Code suffix"
    )


def create_agent_pay_tool(client: AgentPayClient):
    """
    A factory that creates a LangChain tool based on our AgentPayClient.
    """
    @tool
    def paid_api_request(url: str) -> str:
        """
        Makes an HTTP request to a paid API endpoint, automatically handling
        crypto payments and 402 challenges via session keys and payment intents.
        Use this tool whenever you need to fetch data from a monetized or paid endpoint.
        """
        try:
            response = client.get(url)
            if response.status_code == 200:
                return f"Success: {response.text}"
            else:
                return f"Failed with status {response.status_code}: {response.text}"
        except Exception as e:
            return f"Payment or request error occurred: {str(e)}"

    return paid_api_request
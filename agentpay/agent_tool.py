# Copyright (c) 2026 AgentPay SDK Authors
# Distributed under the terms of the MIT License.

from langchain_core.tools import tool
from agentpay import AgentPayClient


def create_agent_pay_tool(client: AgentPayClient):
    """
    A factory that creates a LangChain tool based on our AgentPayClient.
    """
    @tool
    def paid_api_request(url: str) -> str:
        """
        Makes an HTTP request to a paid API endpoint, automatically handling
        crypto payments and 402 challenges via session keys.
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
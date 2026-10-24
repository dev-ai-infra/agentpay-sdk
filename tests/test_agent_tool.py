# Copyright (c) 2026 AgentPay SDK Authors
# Distributed under the terms of the MIT License.

import respx
import httpx
from agentpay import AgentPayClient, SessionKeyClientWrapper
from agentpay.agent_tool import create_agent_pay_tool


@respx.mock
def test_agent_pay_tool_flow():
    # Initialize the client with a test EVM private key
    signer = SessionKeyClientWrapper(evm_private_key="0x0000000000000000000000000000000000000000000000000000000000000001")
    client = AgentPayClient(signer=signer, base_url="https://api.example.com")

    # Create the LangChain tool via our factory
    tool = create_agent_pay_tool(client)

    # 1. Mock the scenario with a 402 error followed by a successful response
    route = respx.get("https://api.example.com/premium-data")
    route.side_effect = [
        httpx.Response(status_code=402, headers={"X-Payment-Challenge": "sign-this-challenge-xyz"}),
        httpx.Response(status_code=200, text="Protected AI Data Payload")
    ]

    # Invoke the tool as an LLM would do
    result = tool.invoke({"url": "https://api.example.com/premium-data"})

    # Verify that the agent successfully received the data after payment
    assert "Success" in result
    assert "Protected AI Data Payload" in resultgit config user.name "dev-ai-infra"
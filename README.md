# AgentPay SDK

**AgentPay SDK** is an autonomous cryptographic payment client and toolsuite designed for AI agents. It seamlessly handles HTTP `402 Payment Required` challenges by automatically signing authorization payloads using session keys (supporting EVM and Solana chains) and resuming requests without manual intervention.

---

## Key Features

- **Automated 402 Handling**: Intercepts HTTP `402 Payment Required` responses, extracts payment challenges, signs them on-the-fly, and retries the request.
- **Cross-Chain Session Keys**: Native cryptographic signing support for EVM (e.g., Base) and Solana private keys via `SessionKeyClientWrapper`.
- **LangChain Integration**: Built-in factory tool (`create_agent_pay_tool`) allowing LangChain agents to autonomously pay for paywalled APIs and endpoints.
- **Asynchronous & Fast**: Powered by `httpx` for efficient, non-blocking network operations.

---

## Installation

    pip install -e .

---

## Quickstart

### 1. Basic HTTP Client Usage

    from agentpay import AgentPayClient, SessionKeyClientWrapper

    # Initialize signer with private key (EVM or Solana)
    signer = SessionKeyClientWrapper(
        evm_private_key="YOUR_EVM_PRIVATE_KEY"
    )

    # Create AgentPay HTTP client
    client = AgentPayClient(signer=signer, base_url="https://api.example.com")

    # Make request; 402 Payment Required challenges are handled automatically
    response = client.get("/premium-endpoint")
    print(response.text)

### 2. LangChain Agent Tool Integration

    from agentpay import AgentPayClient, SessionKeyClientWrapper
    from agentpay.agent_tool import create_agent_pay_tool

    signer = SessionKeyClientWrapper(evm_private_key="YOUR_EVM_PRIVATE_KEY")
    client = AgentPayClient(signer=signer)

    # Instantiate standard LangChain tool
    pay_tool = create_agent_pay_tool(client)

    # Pass `pay_tool` into your LangChain agent tools array:
    # tools = [pay_tool, ...]

---

## Running Tests

Execute integration and unit tests using `pytest`:

    python -m pytest

---

## License

Distributed under the MIT License. See `LICENSE` for more information.
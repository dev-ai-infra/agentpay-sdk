# AgentPay SDK

Autonomous HTTP `402 Payment Required` payment client and toolsuite (`x402-agentpay/1.0`) for AI agents and LangChain tools on Base (USDC). It intercepts `402` challenges, handles payment proofs with exact 6-decimal `Decimal` precision, and retries requests automatically without retry loops on hard policy or rate-limit rejections.

## Key Features

- **Automated `x402-agentpay/1.0` Flow**: Intercepts HTTP `402 Payment Required` responses, parses split & fee terms, attaches payment proof (`X-Payment`), and retries requests.
- **Session Keys & Exact USDC Math**: Signs and builds payment payloads via `SessionKeyClientWrapper` with 6-decimal `Decimal` precision (`0.25%` standard take-rate, `0.10%` liquidity premium on low-latency / session-key flows, and builder tracking).
- **Safe Failure Handling (`400 / 403 / 429`)**: Fails fast without retry loops on guardrail violations (`MAX_AMOUNT_EXCEEDED`, `RECIPIENT_NOT_ALLOWED`, `INVALID_BUILDER_CODE`) and subscription rate limits (`RATE_LIMIT_EXCEEDED`, e.g., `2 RPS` on `community` vs higher throughput on `enterprise`).
- **LangChain Integration**: Ready-to-use tool factory `create_agent_pay_tool` (`agentpay.agent_tool`) so agents can pay for gated endpoints autonomously.
- **Async Transport**: Built on `httpx` for non-blocking execution.

## Installation

```bash
pip install -e .
```

## Quickstart

### 1. Basic HTTP Client Usage

```python
from agentpay import AgentPayClient, SessionKeyClientWrapper

signer = SessionKeyClientWrapper(
    evm_private_key="YOUR_EVM_PRIVATE_KEY"
)

client = AgentPayClient(
    signer=signer,
    base_url="[https://api.example.com](https://api.example.com)"  # replace with live gateway endpoint once published
)

response = client.get("/premium-endpoint")
print(response.status_code, response.text)
```

### 2. LangChain Agent Tool Integration

```python
from agentpay import AgentPayClient, SessionKeyClientWrapper
from agentpay.agent_tool import create_agent_pay_tool

signer = SessionKeyClientWrapper(evm_private_key="YOUR_EVM_PRIVATE_KEY")
client = AgentPayClient(signer=signer, base_url="[https://api.example.com](https://api.example.com)")

pay_tool = create_agent_pay_tool(client)

# Pass `pay_tool` into your LangChain agent tools array:
# tools = [pay_tool, ...]
```

## Running Tests

```bash
python -m pytest
```

## License

MIT License. See `LICENSE` for details.
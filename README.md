# AgentPay SDK

Autonomous HTTP `402 Payment Required` payment client and toolsuite (`x402-agentpay/1.0`) for AI agents and LangChain tools on Base (USDC). It intercepts `402` challenges, handles payment proofs with exact 6-decimal `Decimal` precision, and retries requests automatically without retry loops on hard policy or rate-limit rejections.

## Key Features

- **Automated `x402-agentpay/1.0` Flow**: Intercepts HTTP `402 Payment Required` responses, parses split and fee terms, attaches payment proof (`X-Payment`), and retries requests.
- **Session Keys & Exact USDC Math**: Signs and builds payment payloads via `SessionKeyClientWrapper` with 6-decimal `Decimal` precision (`0.25%` standard take-rate, `0.10%` liquidity premium on low-latency / session-key flows, builder code compatibility `bc_jt46z84t` / `0xbc46z84t`, and Base Mainnet treasury `0x5d0BB75312FDe8A27cde8cC2A699C4df875706B0`).
- **Safe Failure Handling (`400 / 403 / 429`)**: Fails fast without retry loops on guardrail violations (`MAX_AMOUNT_EXCEEDED`, `RECIPIENT_NOT_ALLOWED`, `INVALID_BUILDER_CODE`) and subscription rate limits (`RATE_LIMIT_EXCEEDED`, e.g., `2 RPS` on `community` vs `50+ RPS` on `enterprise`).
- **LangChain Integration**: Ready-to-use tool factory `create_agent_pay_tool` (`agentpay.agent_tool`) so agents can pay for gated endpoints autonomously.
- **Async Transport**: Built on `httpx` for non-blocking execution.

## Pricing & Runtime Mode

> Runtime status: operating under a **$0** infrastructure constraint (local `http://127.0.0.1:8000` or on-demand tunnel gateway; no paid 24/7 hosting, custom domain, or SLA until verifiable traffic is established).

| Tier | Throughput | Fees & Settlement | Target Audience |
| :--- | :--- | :--- | :--- |
| **Community** | Up to **2 RPS** (free) | Base `x402-agentpay/1.0` flow, 6-decimal USDC accounting | Local tests, prototypes, early agent integrations |
| **Enterprise** | **50+ RPS** | `0.25%` gateway fee + `instant_settlement` (`+0.10%`), dedicated capacity under traffic | Agent platforms, B2B data and inference providers |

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
    base_url="http://127.0.0.1:8000"  # replace with an on-demand tunnel or live gateway URL when exposed
)

response = client.get("/premium-endpoint")
print(response.status_code, response.text)
```

### 2. LangChain Agent Tool Integration

```python
from agentpay import AgentPayClient, SessionKeyClientWrapper
from agentpay.agent_tool import create_agent_pay_tool

signer = SessionKeyClientWrapper(evm_private_key="YOUR_EVM_PRIVATE_KEY")
client = AgentPayClient(signer=signer, base_url="http://127.0.0.1:8000")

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
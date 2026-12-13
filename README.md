# On-chain Execution Cost Research

Read-only research into public on-chain execution costs, initially using Ethereum Uniswap V3 pools.

## Components kept separate
- Pool swap fee
- Spread
- Price impact / slippage
- Gas
- MEV

The collector samples top pools by 24-hour USD volume and recent trades through GeckoTerminal's public API. It records pool fee metadata where available. Trade prints are not executable quotes and do not by themselves establish realized slippage, gas, or MEV.

## Run
```bash
python scripts/onchain_cost_research.py --network eth --dex uniswap_v3 --pools 2 --trades 10 --output reports/latest.json
python -m unittest discover -s tests -v
```

GitHub Actions uses GitHub-hosted runners only. No laptop or self-hosted runner is required.

## Guardrails
- Public data only; no wallet connection, signing, order placement, or trading.
- Missing evidence remains unavailable, never silently zero.
- Pool fees are not a complete trader-level execution cost.
- A single DEX sample is not representative of the whole on-chain market.

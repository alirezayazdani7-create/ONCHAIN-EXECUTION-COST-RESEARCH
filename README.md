# On-chain Execution Cost Research

Read-only, reproducible research into public on-chain execution costs.

## Components kept separate
- Pool swap fee
- Spread
- Price impact / slippage
- Gas
- MEV

The initial collector samples Ethereum trending pools and recent trades through GeckoTerminal's public API. It records pool fee metadata and observed trade prints. It does **not** claim that trade prints are executable quotes or measure realized slippage, gas, or MEV.

## Run
```bash
python scripts/onchain_cost_research.py --network eth --pools 3 --trades 10 --output reports/latest.json
python -m unittest discover -s tests -v
```

GitHub Actions uses GitHub-hosted runners only. No personal laptop or self-hosted runner is required.

## Guardrails
- Public data only; no wallet connection, signing, order placement, or trading.
- Missing evidence remains unavailable, never silently zero.
- Pool fees are not a complete trader-level execution cost.
- Trending pools are a discovery sample, not a representative market-wide sample.

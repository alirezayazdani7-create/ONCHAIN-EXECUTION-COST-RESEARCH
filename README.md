# On-chain Execution Cost Research

Read-only Ethereum Uniswap V3 research. The collector keeps these components separate:
- Pool swap fee
- Spread
- Price impact / slippage
- Gas
- MEV

It captures recent pool swaps, resolves unique transaction receipts, calculates transaction-level gas fees, converts gas to USD with timestamp-aligned historical ETH prices, and simulates fixed-notional swaps through Uniswap V3 QuoterV2 at a single current block.

## Run
\`\`\`bash
python scripts/onchain_cost_research.py --network eth --dex uniswap_v3 --pools 2 --trades 10 --notionals 100,500,1000 --output reports/latest.json
python -m unittest discover -s tests -v
\`\`\`

GitHub Actions uses GitHub-hosted runners only. No wallet, signing, order placement, or trading.

## Interpretation limits
- Transaction gas is transaction-level and can include router and other operations; it cannot always be attributed to one pool leg.
- Gas bps uses the largest observed pool trade per unique transaction as a notional proxy.
- Fixed-notional quotes are current-state simulations, not historical realized fills.
- Price impact is estimated against spot after excluding the pool fee tier; spread is not separately measured.
- MEV requires separate attribution evidence.
- Missing evidence remains null, never silently zero.

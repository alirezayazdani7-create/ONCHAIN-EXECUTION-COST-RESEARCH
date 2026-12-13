# Methodology

| Component | Evidence required | Initial status |
|---|---|---|
| Pool swap fee | Pool fee tier and swap notional | Pool detail endpoint captured where available |
| Spread | Executable bid/ask at same time and size | Not measured |
| Price impact / slippage | Pre-trade quote and realized execution for defined notional | Not measured from prints alone |
| Gas | Receipt gas used × effective gas price, converted using timestamp-aligned ETH/USD | Not measured |
| MEV | Transaction ordering/bundle evidence and defensible counterfactual | Not measured |

The trending-pools endpoint is used for discovery. The collector then calls the specific-pool detail endpoint because fee metadata is exposed on that response, not reliably on the trending-pool summary. The collector also samples recent trades.

For fee rate f and notional N, estimated pool fee USD = N × f. This is a pool-level estimate, not the complete execution cost for a trader. Do not double a one-way fee for a round trip unless both legs' routes and fee tiers are known.

A volume-weighted pool fee is descriptive only: sum(volume_i × fee_rate_i) / sum(volume_i).

## Data quality
- Missing values remain null; never replace missing evidence with zero.
- Trending-pool selection is biased.
- Trade prints are not executable quotes and do not reveal intended order size, pre-trade mid-price, or alternative routes.
- Gas needs transaction receipts and time-aligned conversion prices.
- MEV requires separate evidence; do not infer it from price differences alone.

## Next stages
1. Repeatable timestamped pool/trade snapshots.
2. Transaction receipt joins for gas.
3. Quote/route sampling at fixed notionals for spread and price impact.
4. A documented MEV source and attribution method.
5. Like-for-like comparison with internal CEX assumptions.

## API references
- [GeckoTerminal API documentation](https://api.geckoterminal.com/docs/index.html)

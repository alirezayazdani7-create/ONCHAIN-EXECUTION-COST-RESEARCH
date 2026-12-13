# Methodology v2

## Components

| Component | Method | Interpretation |
|---|---|---|
| Pool fee | Read the fee() value from the Uniswap V3 pool contract | Exact pool tier, not total trader cost |
| Spread | Executable bid/ask quotes | Not yet measured separately |
| Price impact | QuoterV2 exact-input simulation at fixed USD notionals, compared with spot output after removing pool fee | Current-state model estimate, not historical realized slippage |
| Gas | gasUsed × effectiveGasPrice from each unique transaction receipt | Full transaction cost, not necessarily attributable to one pool leg |
| Gas USD | Receipt gas cost in ETH × historical ETH/USD from DefiLlama at trade timestamp | Time-aligned external conversion |
| MEV | Requires ordering/bundle and counterfactual evidence | Not measured |

## Fixed-notional quote calculation

For each pool, the collector reads token0, token1, decimals, fee, and slot0.sqrtPriceX96 at one Ethereum block. It simulates exact-input quotes in both directions for $100, $500, and $1,000 using Uniswap V3 QuoterV2.

The spot ratio is derived from:

sqrtPriceX96² / 2¹⁹²

It is converted to human token units using token decimals. Estimated ex-fee price impact is:

impact_bps = (1 - quoted_output / (spot_expected_output × (1 - fee_tier/1,000,000))) × 10,000

Total shortfall against spot includes both the pool fee and price impact. Spread is not isolated by this method.

## Gas calculation

For each unique transaction hash:

gas_ETH = gasUsed × effectiveGasPrice / 10¹⁸

gas_USD = gas_ETH × historical_ETH_USD

The collector avoids double-counting duplicate hashes. For a rough gas-bps comparison, it divides total gas USD by the largest observed pool trade notional for each unique transaction. This is only a notional proxy: one transaction may route through several pools or perform additional actions.

## Data quality
- Current quotes and historical transaction receipts are different observation types; do not label current quote simulation as realized historical slippage.
- Missing data remains null.
- Pool sample is limited to top selected Uniswap V3 pools.
- USD token pricing uses DefiLlama current price snapshots; ETH gas conversion uses historical ETH price.
- MEV is not inferred from gas or slippage alone.

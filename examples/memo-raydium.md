# Due-Diligence Memo: Raydium (RAY)

Generated 2026-12-08T09:47:53Z by Long-Tail Scout. Every figure below is copied from a cited API/RPC response; nothing is estimated or predicted. Not financial advice.

**Verdict:** MIXED — tradable structure with named weaknesses below; size and exit liquidity need care.
**Rubric score:** 72/100 (components in the scorecard; unscored components mean source data was unavailable, listed under Gaps).

## Snapshot

| Metric | Value |
|---|---|
| Price | $1.2100 |
| Market cap (rank #112) | $327.31M |
| Fully diluted valuation | $672.90M |
| 24h volume | $15.84M |
| Volume / market cap | 0.048 |
| 24h change | -2.69% |
| 7d change | -9.18% |
| Distance from ATH | -92.80% |
| Solana mint | `4k3Dyjzvzp8eMZWUXbBCjEvwSkkk59S5iCNLY3QrkX6R` |
| Categories | Decentralized Exchange (DEX), Exchange-based Tokens, Decentralized Finance (DeFi), Yield Farming, Automated Market Maker (AMM) |

## Liquidity (Solana DEX pools)

20 pools, total reserves $12.31M.

| Pool | DEX | Reserves | 24h volume | Created |
|---|---|---|---|---|
| RAY / USDC | raydium | $5.36M | $428.7K | 2026-05-01 |
| RAY / SOL | raydium | $3.10M | $111.8K | 2026-05-01 |
| RAY / USDT | raydium | $1.32M | $102.5K | 2026-05-01 |
| RAY / SOL 0.05% | raydium-clmm | $1.18M | $1.77M | 2026-05-01 |
| RAY / SOL 0.25% | raydium-clmm | $329.8K | $17.1K | 2026-05-01 |

## Holders & authorities (Solana RPC)

- Circulating supply (RPC): 554,997,251.08 (decimals 6)
- Holder count (CoinGecko): 214,296
- Top-10 holders: 82.9% of supply (source: coingecko). Note: top holders include DEX pool vaults and treasuries, so raw concentration overstates insider control — check the addresses before concluding.
- GeckoTerminal score: 94.8/100 (pool 100.0, transaction 100.0, creation 100.0, info 100.0, holders 87.5)
- Honeypot check (CoinGecko): FLAGGED, but conflicts with GT score/liquidity/authorities — see Risk flags
- Mint authority: renounced (none)
- Freeze authority: renounced (none)

## Category peers (decentralized-exchange)

| Token | Market cap | 24h | 7d |
|---|---|---|---|
| Hyperliquid (HYPE) | $14.10B | -3.89% | -14.44% |
| Uniswap (UNI) | $2.41B | -2.76% | -20.34% |
| Aster (ASTER) | $1.00B | +1.22% | -19.31% |
| Pump.fun (PUMP) | $830.16M | -0.93% | -19.88% |
| Jupiter (JUP) | $669.95M | -5.36% | -17.41% |
| Lighter (LIT) | $470.73M | -6.98% | -35.00% |

Peer median 24h move: -3.32% across 6 peers shown.

## Risk flags

- [AMBER] CoinGecko token info flags is_honeypot=true, but that conflicts with its own GT score (94.8/100), $12.31M of pool liquidity, and renounced mint/freeze authorities. GeckoTerminal's honeypot detector false-positives on some established tokens; do not trust either signal alone — verify sellability with a small test trade.
- [AMBER] Top-10 accounts hold 82.9% of supply (includes pool/treasury accounts; verify before acting).

## Scorecard (transparent rubric)

| Component | Score | Basis |
|---|---|---|
| liquidity | 25/25 | pool reserves $12.31M ≥ $1M |
| concentration | 2/25 | top-10 holders 82.9% > 70% |
| authorities | 25/25 | mint authority renounced; freeze authority renounced |
| activity | 10/15 | 24h volume/mcap 0.048 in 0.03–0.10 |
| data | 10/10 | 100% of expected fields present |

## Data gaps

- holder data unavailable: Solana RPC getTokenLargestAccounts failed: HTTP 403

## Sources

- Coin profile & market data: `GET /coins/raydium?localization=false&tickers=false&market_data=true&community_data=false&developer_data=false&sparkline=false` @ 2026-12-08T09:47:53Z
- DEX pools: `GET /onchain/networks/solana/tokens/4k3Dyjzvzp8eMZWUXbBCjEvwSkkk59S5iCNLY3QrkX6R/pools` @ 2026-12-08T09:47:54Z
- Token info (holders, GT score, honeypot): `GET /onchain/networks/solana/tokens/4k3Dyjzvzp8eMZWUXbBCjEvwSkkk59S5iCNLY3QrkX6R/info` @ 2026-12-08T09:47:41Z
- Token supply: Solana RPC `getTokenSupply` via api.mainnet-beta.solana.com @ 2026-12-08T09:52:20Z
- Mint authorities: Solana RPC `getAccountInfo` via api.mainnet-beta.solana.com @ 2026-12-08T09:52:54Z
- Category peers (decentralized-exchange): `GET /coins/markets?vs_currency=usd&order=market_cap_desc&per_page=50&page=1&sparkline=false&price_change_percentage=24h%2C7d&category=decentralized-exchange` @ 2026-12-08T09:48:29Z

Data provided by CoinGecko (https://www.coingecko.com/en/api) and Solana mainnet RPC. This memo is an automated summary of public market/on-chain data, not financial advice.

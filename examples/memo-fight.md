# Due-Diligence Memo: FIGHT (FIGHT)

Generated 2026-12-08T09:49:13Z by Long-Tail Scout. Every figure below is copied from a cited API/RPC response; nothing is estimated or predicted. Not financial advice.

**Verdict:** FRAGILE — multiple structural weaknesses; treat as high-risk. A RED flag is present (see Risk flags) — resolve it before anything else.
**Rubric score:** 61/100 (components in the scorecard; unscored components mean source data was unavailable, listed under Gaps).

## Snapshot

| Metric | Value |
|---|---|
| Price | $0.00013688 |
| Market cap (rank #4893) | $136.8K |
| Fully diluted valuation | $136.8K |
| 24h volume | $73.85 |
| Volume / market cap | 0.001 |
| 24h change | -4.38% |
| 7d change | -17.41% |
| Distance from ATH | -99.77% |
| Solana mint | `KMnDBXcPXoz6oMJW5XG4tXdwSWpmWEP2RQM1Uujpump` |
| Categories | Solana Ecosystem, Meme, Solana Meme, Pump.fun Ecosystem |

## Liquidity (Solana DEX pools)

20 pools, total reserves $282.6K.

| Pool | DEX | Reserves | 24h volume | Created |
|---|---|---|---|---|
| FIGHT / SOL | raydium | $96.9K | $64.70 | 2024-07-13 |
| FIGHT / SOL | meteora | $62.0K | $0.00 | 2024-07-20 |
| Barron / FIGHT | meteora | $48.8K | $0.00 | 2025-01-18 |
| FIGHT / SOL | meteora | $17.8K | $0.00 | 2025-01-19 |
| FIGHT / SOL | meteora | $13.5K | $0.00 | 2024-07-14 |

## Holders & authorities (Solana RPC)

- Circulating supply (RPC): 999,584,742.30 (decimals 6)
- Holder count (CoinGecko): 9,408
- Top-10 holders: 51.0% of supply (source: coingecko). Note: top holders include DEX pool vaults and treasuries, so raw concentration overstates insider control — check the addresses before concluding.
- GeckoTerminal score: 66.2/100 (pool 65.714, transaction 0.0, creation 100.0, info 100.0, holders 86.25)
- Honeypot check (CoinGecko): FLAGGED
- Mint authority: renounced (none)
- Freeze authority: renounced (none)

## Category peers (meme-token)

| Token | Market cap | 24h | 7d |
|---|---|---|---|
| Dogecoin (DOGE) | $7.74B | -2.17% | -16.99% |
| Shiba Inu (SHIB) | $1.97B | -0.14% | -10.47% |
| Pepe (PEPE) | $1.56B | +0.29% | +1.24% |
| MemeCore (M) | $1.46B | +27.34% | -11.54% |
| 币安人生 (BinanceLife) (币安人生) | $490.29M | -0.97% | +6.07% |
| Ape and Pepe (APEPE) | $313.44M | +3.65% | -0.77% |

Peer median 24h move: +0.08% across 6 peers shown.

## Risk flags

- [RED] CoinGecko token info flags this token as a honeypot (is_honeypot=true): buys may succeed while sells are blocked.
- [AMBER] Top-10 accounts hold 51.0% of supply (includes pool/treasury accounts; verify before acting).

## Scorecard (transparent rubric)

| Component | Score | Basis |
|---|---|---|
| liquidity | 17/25 | pool reserves $282.6K in $100K–$1M |
| concentration | 8/25 | top-10 holders 51.0% in 50–70% |
| authorities | 25/25 | mint authority renounced; freeze authority renounced |
| activity | 1/15 | 24h volume/mcap 0.001 < 0.01 |
| data | 10/10 | 100% of expected fields present |

## Data gaps

- holder data unavailable: Solana RPC getTokenLargestAccounts failed: HTTP 403

## Sources

- Coin profile & market data: `GET /coins/fight?localization=false&tickers=false&market_data=true&community_data=false&developer_data=false&sparkline=false` @ 2026-12-08T09:49:13Z
- DEX pools: `GET /onchain/networks/solana/tokens/KMnDBXcPXoz6oMJW5XG4tXdwSWpmWEP2RQM1Uujpump/pools` @ 2026-12-08T09:49:14Z
- Token info (holders, GT score, honeypot): `GET /onchain/networks/solana/tokens/KMnDBXcPXoz6oMJW5XG4tXdwSWpmWEP2RQM1Uujpump/info` @ 2026-12-08T09:49:15Z
- Token supply: Solana RPC `getTokenSupply` via api.mainnet-beta.solana.com @ 2026-12-08T09:52:56Z
- Mint authorities: Solana RPC `getAccountInfo` via api.mainnet-beta.solana.com @ 2026-12-08T09:53:29Z
- Category peers (meme-token): `GET /coins/markets?vs_currency=usd&order=market_cap_desc&per_page=50&page=1&sparkline=false&price_change_percentage=24h%2C7d&category=meme-token` @ 2026-12-08T09:49:49Z

Data provided by CoinGecko (https://www.coingecko.com/en/api) and Solana mainnet RPC. This memo is an automated summary of public market/on-chain data, not financial advice.

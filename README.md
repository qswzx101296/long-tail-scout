# Long-Tail Scout — Solana Token Due-Diligence Agent

An autonomous research agent for Solana's long tail. Give it a token and it
produces a due-diligence memo in seconds: liquidity, holder concentration,
mint/freeze authorities, honeypot checks, category peers, and a transparent
0–100 structural score — **every figure copied from a cited CoinGecko API or
Solana RPC response**. It can also explain *why* a token moved (only when the
data supports a driver) and screen the whole Solana ecosystem into a daily
long-tail brief.

Built for the CoinGecko × Superteam **Long Tail hackathon — AI Agents track**.
Pure Python 3 standard library: no dependencies to install.

## What it does

| Command | Output |
|---|---|
| `scout memo <token>` | Full due-diligence memo: snapshot, DEX liquidity, holders & authorities, peers, risk flags, scorecard, sources |
| `scout why <token>` | Sourced explanation of the 24h move (volume spike, category flow, trending, fresh pools — or an explicit "idiosyncratic" verdict) |
| `scout brief` | Daily brief: biggest long-tail movers and most active tokens across 250 Solana-ecosystem markets |
| `scout ping` | API connectivity check |

Grounding rules the agent follows:

- **No invented numbers.** Each figure is copied from an API/RPC payload and
  the memo's Sources section lists the exact endpoint and UTC fetch time.
- **Transparent rubric.** The 0–100 score is plain arithmetic over five
  components (liquidity 25, concentration 25, authorities 25, activity 15,
  data completeness 10); unscored components mean the source data was
  unavailable and are listed under Data gaps — never silently zeroed.
- **Conflicting signals are reported as conflicts.** Example: GeckoTerminal's
  honeypot flag fires on Raydium while its own GT score (94.8), $12.3M of pool
  liquidity, and renounced authorities say otherwise. The memo flags the
  contradiction and tells you to verify with a small test trade instead of
  parroting either signal.
- **No predictions, no advice.** Memos describe structure and history only.

## Quick start

```bash
git clone https://github.com/qswzx101296/long-tail-scout.git
cd long-tail-scout
cp .env.example .env        # add your CoinGecko API key
python3 -m scout ping
python3 -m scout memo raydium
python3 -m scout why starpower
python3 -m scout brief --out brief.md
python3 -m unittest discover -s tests   # 16 fixture tests, no network needed
```

Requires Python 3.10+. The CoinGecko key is read from `COINGECKO_API_KEY`
(environment or `.env`) and sent only as the `x-cg-pro-api-key` header. It is
never written to output, logs, or this repo.

## Screenshots

![Due-diligence memo for Raydium](screenshots/memo-raydium.png)

![Memo for a risky long-tail token](screenshots/memo-fight.png)

![Daily long-tail brief](screenshots/brief.png)

![Why did it move](screenshots/why-starpower.png)

Sample outputs generated from live data are in [`examples/`](examples/).

## How Coingecko API is used

Base URL `https://pro-api.coingecko.com/api/v3`, header `x-cg-pro-api-key`.
Responses are cached on disk for 300s (configurable) to respect rate limits.

| Endpoint | Used for |
|---|---|
| `GET /ping` | connectivity check |
| `GET /search?query=` | resolve symbol/name → coin id |
| `GET /coins/{id}` | price, market cap, FDV, volume, changes, categories, Solana mint |
| `GET /coins/{id}/market_chart` | 7-day price/volume history for move explanation |
| `GET /coins/markets?category=` | category peers; Solana-ecosystem screen for the brief |
| `GET /coins/categories/list` | map category display names → API category ids |
| `GET /search/trending` | attention-spike detection in `why` |
| `GET /onchain/networks/solana/tokens/{address}/pools` | DEX pool reserves, volumes, pool age |
| `GET /onchain/networks/solana/tokens/{address}/info` | holder count + top-10 distribution, GT score, honeypot flag, developer holdings |

Every payload is wrapped with its endpoint and fetch timestamp
(`scout/client.py:Sourced`) so memos can cite figures precisely.

## How Solana is used

Solana mainnet JSON-RPC (`https://api.mainnet-beta.solana.com`, with public
fallbacks when throttled; the serving host is cited in each memo):

| Method | Used for |
|---|---|
| `getTokenSupply` | live on-chain supply + decimals |
| `getTokenLargestAccounts` | largest-holder cross-check (when the endpoint allows it) |
| `getAccountInfo` (base64) | parse the SPL mint account directly: mint authority, freeze authority, supply, decimals |

The mint parser (`scout/solana.py:parse_mint_account`) reads the 82-byte SPL
mint layout and base58-encodes authority pubkeys — no SDK required.

## Architecture

```
scout/
  client.py   CoinGecko Pro client — source-tagged responses, disk cache
  solana.py   Solana RPC client — supply, holders, SPL mint parser, RPC fallbacks
  memo.py     due-diligence builder + transparent rubric + markdown renderer
  movers.py   move explainer + daily long-tail brief
  cli.py      argparse CLI (memo / why / brief / ping)
tests/        16 fixture-based unit tests (mint parsing, scoring, rendering)
examples/     memos/brief generated from live data
```

## Built during the hackathon

This project was built from scratch during the Long Tail build window
(1–15 Dec 2026) for the AI Agents track. It is a different project from the
same team's Analytics-track entry (Solana Long-Tail Radar dashboard), as the
hackathon rules require one project per track.

## Data attribution

Data provided by [CoinGecko](https://www.coingecko.com/en/api) and Solana
mainnet RPC. Memos are automated summaries of public market and on-chain
data — not financial advice.

## License

MIT

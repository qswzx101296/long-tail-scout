"""Due-diligence memo builder.

Grounding rule: every number in a memo is copied from an API/RPC response
and carries a source citation (endpoint + UTC fetch time). The rubric is
transparent arithmetic over those numbers — no invented figures, no
price predictions, no financial advice.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field

from .client import ApiError, CoinGeckoClient, Sourced
from .solana import SolanaRpc


def fmt_usd(v: float | None) -> str:
    if v is None:
        return "n/a"
    if abs(v) >= 1e9:
        return f"${v / 1e9:,.2f}B"
    if abs(v) >= 1e6:
        return f"${v / 1e6:,.2f}M"
    if abs(v) >= 1e3:
        return f"${v / 1e3:,.1f}K"
    return f"${v:,.2f}"


def fmt_price(v: float | None) -> str:
    if v is None:
        return "n/a"
    if v >= 1:
        return f"${v:,.4f}"
    if v >= 0.01:
        return f"${v:,.5f}"
    return f"${v:,.8f}"


def fmt_pct(v: float | None) -> str:
    if v is None:
        return "n/a"
    return f"{v:+.2f}%"


@dataclass
class Flag:
    level: str  # "red" | "amber" | "green" | "info"
    text: str


@dataclass
class MemoData:
    coin_id: str
    name: str
    symbol: str
    generated_at: str
    snapshot: dict = field(default_factory=dict)
    pools: dict = field(default_factory=dict)
    holders: dict = field(default_factory=dict)
    momentum: dict = field(default_factory=dict)
    peers: list = field(default_factory=list)
    peer_category: str | None = None
    flags: list[Flag] = field(default_factory=list)
    score: dict = field(default_factory=dict)
    sources: list[str] = field(default_factory=list)
    gaps: list[str] = field(default_factory=list)


def resolve_coin(client: CoinGeckoClient, query: str) -> tuple[str, Sourced]:
    """Resolve a user query (coin id, symbol, or name) to a CoinGecko coin id."""
    q = query.strip().lower()
    try:
        coin = client.coin(q)
        if isinstance(coin.data, dict) and coin.data.get("id") == q:
            return q, coin
    except ApiError:
        pass
    search = client.search(query)
    coins = (search.data or {}).get("coins") or []
    if not coins:
        raise ApiError(f"no CoinGecko coin matches '{query}'")
    exact = [c for c in coins if c.get("symbol", "").lower() == q or c.get("id") == q]
    chosen = exact[0] if exact else coins[0]
    return chosen["id"], client.coin(chosen["id"])


def _pool_stats(pools_payload: object) -> dict:
    rows = []
    if isinstance(pools_payload, dict):
        rows = pools_payload.get("data") or []
    parsed = []
    for row in rows:
        attrs = row.get("attributes") or {}
        try:
            reserve = float(attrs.get("reserve_in_usd") or 0)
        except (TypeError, ValueError):
            reserve = 0.0
        vol = (attrs.get("volume_usd") or {}).get("h24")
        try:
            vol = float(vol) if vol is not None else None
        except (TypeError, ValueError):
            vol = None
        parsed.append(
            {
                "name": attrs.get("name") or row.get("id") or "?",
                "dex": (row.get("relationships") or {}).get("dex", {}).get("data", {}).get("id"),
                "reserve_usd": reserve,
                "volume_24h_usd": vol,
                "created_at": attrs.get("pool_created_at"),
            }
        )
    parsed.sort(key=lambda p: p["reserve_usd"], reverse=True)
    total = sum(p["reserve_usd"] for p in parsed)
    return {
        "count": len(parsed),
        "total_reserve_usd": total,
        "top": parsed[:5],
        "top_share": (parsed[0]["reserve_usd"] / total) if parsed and total > 0 else None,
    }


def score_memo(m: MemoData) -> dict:
    """Transparent 0-100 rubric. Each component cites its input figures."""
    parts: dict[str, dict] = {}

    reserve = m.pools.get("total_reserve_usd")
    if reserve is None:
        parts["liquidity"] = {"score": None, "note": "no pool data"}
    elif reserve >= 1_000_000:
        parts["liquidity"] = {"score": 25, "note": f"pool reserves {fmt_usd(reserve)} ≥ $1M"}
    elif reserve >= 100_000:
        parts["liquidity"] = {"score": 17, "note": f"pool reserves {fmt_usd(reserve)} in $100K–$1M"}
    elif reserve >= 10_000:
        parts["liquidity"] = {"score": 8, "note": f"pool reserves {fmt_usd(reserve)} in $10K–$100K"}
    else:
        parts["liquidity"] = {"score": 2, "note": f"pool reserves {fmt_usd(reserve)} < $10K"}

    top10 = m.holders.get("top10_share")
    if top10 is None:
        parts["concentration"] = {"score": None, "note": "no holder data"}
    elif top10 <= 0.30:
        parts["concentration"] = {"score": 25, "note": f"top-10 holders {top10:.1%} ≤ 30%"}
    elif top10 <= 0.50:
        parts["concentration"] = {"score": 16, "note": f"top-10 holders {top10:.1%} in 30–50%"}
    elif top10 <= 0.70:
        parts["concentration"] = {"score": 8, "note": f"top-10 holders {top10:.1%} in 50–70%"}
    else:
        parts["concentration"] = {"score": 2, "note": f"top-10 holders {top10:.1%} > 70%"}

    auth = 0
    notes = []
    if m.holders.get("mint_authority") is None and "mint_authority" in m.holders:
        auth += 13
        notes.append("mint authority renounced")
    elif m.holders.get("mint_authority"):
        notes.append("mint authority ACTIVE (supply can inflate)")
    if m.holders.get("freeze_authority") is None and "freeze_authority" in m.holders:
        auth += 12
        notes.append("freeze authority renounced")
    elif m.holders.get("freeze_authority"):
        notes.append("freeze authority ACTIVE (accounts can be frozen)")
    parts["authorities"] = {
        "score": auth if notes else None,
        "note": "; ".join(notes) if notes else "no mint data",
    }

    vol_mcap = m.snapshot.get("volume_mcap_ratio")
    if vol_mcap is None:
        parts["activity"] = {"score": None, "note": "no volume/mcap data"}
    elif vol_mcap >= 0.10:
        parts["activity"] = {"score": 15, "note": f"24h volume/mcap {vol_mcap:.3f} ≥ 0.10"}
    elif vol_mcap >= 0.03:
        parts["activity"] = {"score": 10, "note": f"24h volume/mcap {vol_mcap:.3f} in 0.03–0.10"}
    elif vol_mcap >= 0.01:
        parts["activity"] = {"score": 5, "note": f"24h volume/mcap {vol_mcap:.3f} in 0.01–0.03"}
    else:
        parts["activity"] = {"score": 1, "note": f"24h volume/mcap {vol_mcap:.3f} < 0.01"}

    completeness = m.snapshot.get("data_completeness")
    if completeness is None:
        parts["data"] = {"score": None, "note": "completeness unknown"}
    else:
        parts["data"] = {
            "score": round(10 * completeness),
            "note": f"{completeness:.0%} of expected fields present",
        }

    scored = [p["score"] for p in parts.values() if p["score"] is not None]
    total = sum(scored) if scored else None
    max_possible = sum(
        {"liquidity": 25, "concentration": 25, "authorities": 25, "activity": 15, "data": 10}[k]
        for k, p in parts.items()
        if p["score"] is not None
    )
    return {"parts": parts, "total": total, "max_possible": max_possible}


def verdict(score: dict, has_red_flag: bool = False) -> str:
    total, maxp = score.get("total"), score.get("max_possible")
    if total is None or not maxp:
        return "INSUFFICIENT DATA — rubric could not be scored from available sources."
    ratio = total / maxp
    if ratio >= 0.75 and not has_red_flag:
        return "STRUCTURALLY SOUND on the checked dimensions (liquidity, concentration, authorities, activity)."
    if ratio >= 0.50 and not has_red_flag:
        return "MIXED — tradable structure with named weaknesses below; size and exit liquidity need care."
    if ratio >= 0.30:
        note = " A RED flag is present (see Risk flags) — resolve it before anything else." if has_red_flag else ""
        return f"FRAGILE — multiple structural weaknesses; treat as high-risk.{note}"
    return "HIGH RISK — structural red flags dominate the checked dimensions."


def build_memo(client: CoinGeckoClient, rpc: SolanaRpc, query: str) -> MemoData:
    coin_id, coin = resolve_coin(client, query)
    c = coin.data or {}
    md = c.get("market_data") or {}
    m = MemoData(
        coin_id=coin_id,
        name=c.get("name") or coin_id,
        symbol=(c.get("symbol") or "").upper(),
        generated_at=coin.fetched_at,
    )
    m.sources.append(f"Coin profile & market data: {coin.cite()}")

    price = (md.get("current_price") or {}).get("usd")
    mcap = (md.get("market_cap") or {}).get("usd")
    fdv = (md.get("fully_diluted_valuation") or {}).get("usd")
    vol24 = (md.get("total_volume") or {}).get("usd")
    change24 = md.get("price_change_percentage_24h")
    change7 = md.get("price_change_percentage_7d")
    ath_change = (md.get("ath_change_percentage") or {}).get("usd")
    rank = c.get("market_cap_rank")
    expected_fields = [price, mcap, fdv, vol24, change24, change7, rank]
    completeness = sum(1 for v in expected_fields if v is not None) / len(expected_fields)
    m.snapshot = {
        "price_usd": price,
        "market_cap_usd": mcap,
        "fdv_usd": fdv,
        "volume_24h_usd": vol24,
        "volume_mcap_ratio": (vol24 / mcap) if (vol24 and mcap) else None,
        "change_24h_pct": change24,
        "change_7d_pct": change7,
        "ath_change_pct": ath_change,
        "market_cap_rank": rank,
        "categories": c.get("categories") or [],
        "data_completeness": completeness,
    }
    m.momentum = {"change_24h_pct": change24, "change_7d_pct": change7}

    platforms = c.get("platforms") or {}
    mint = platforms.get("solana")
    m.snapshot["solana_mint"] = mint

    # On-chain pools + token info (CoinGecko onchain endpoints)
    if mint:
        try:
            pools = client.onchain_token_pools("solana", mint)
            m.pools = _pool_stats(pools.data)
            m.sources.append(f"DEX pools: {pools.cite()}")
        except ApiError as e:
            m.gaps.append(f"pool data unavailable: {e}")
        try:
            info = client.onchain_token_info("solana", mint)
            attrs = ((info.data or {}).get("data") or {}).get("attributes") or {}
            m.snapshot["websites"] = attrs.get("websites") or []
            m.snapshot["description"] = (attrs.get("description") or "")[:400]
            holders = attrs.get("holders") or {}
            dist = holders.get("distribution_percentage") or {}
            if holders.get("count") is not None:
                m.holders["holder_count"] = holders["count"]
            if dist.get("top_10") is not None:
                try:
                    m.holders["top10_share"] = float(dist["top_10"]) / 100.0
                    m.holders["top10_source"] = "coingecko"
                except (TypeError, ValueError):
                    pass
            if attrs.get("gt_score") is not None:
                m.holders["gt_score"] = attrs["gt_score"]
                m.holders["gt_score_details"] = attrs.get("gt_score_details") or {}
            if attrs.get("is_honeypot") is not None:
                m.holders["is_honeypot"] = bool(attrs["is_honeypot"])
            if attrs.get("developer_holding_percentage") is not None:
                m.holders["developer_holding_pct"] = attrs["developer_holding_percentage"]
            m.sources.append(f"Token info (holders, GT score, honeypot): {info.cite()}")
        except ApiError as e:
            m.gaps.append(f"token info unavailable: {e}")

        # Solana RPC: supply, holders, authorities
        try:
            supply = rpc.token_supply(mint)
            val = (supply.result or {}).get("value") or {}
            m.holders["supply_ui"] = val.get("uiAmount")
            m.holders["decimals"] = val.get("decimals")
            m.sources.append(f"Token supply: {supply.cite()}")
        except RuntimeError as e:
            m.gaps.append(f"supply unavailable: {e}")
        try:
            largest = rpc.largest_accounts(mint)
            accounts = (largest.result or {}).get("value") or []
            amounts = [float(a.get("uiAmount") or 0) for a in accounts]
            supply_ui = m.holders.get("supply_ui")
            if amounts and supply_ui:
                rpc_top10 = sum(amounts[:10]) / supply_ui
                if "top10_share" not in m.holders:
                    m.holders["top10_share"] = rpc_top10
                    m.holders["top10_source"] = "solana-rpc"
                else:
                    m.holders["top10_share_rpc"] = rpc_top10
                m.holders["top1_share"] = amounts[0] / supply_ui
                m.holders["largest_accounts"] = [
                    {"address": a.get("address"), "ui_amount": float(a.get("uiAmount") or 0)}
                    for a in accounts[:5]
                ]
            m.sources.append(f"Largest holders: {largest.cite()}")
        except RuntimeError as e:
            m.gaps.append(f"holder data unavailable: {e}")
        try:
            mint_info, sourced = rpc.mint_info(mint)
            m.holders["mint_authority"] = mint_info.mint_authority
            m.holders["freeze_authority"] = mint_info.freeze_authority
            m.sources.append(f"Mint authorities: {sourced.cite()}")
        except RuntimeError as e:
            m.gaps.append(f"mint info unavailable: {e}")
    else:
        m.gaps.append("no Solana mint in CoinGecko platforms; on-chain checks skipped")

    # Category peers (resolve display name -> API category id)
    categories = [cat for cat in m.snapshot["categories"] if cat]
    peer_cat = None
    ordered = [c for c in categories if c.lower() != "solana ecosystem"] + [
        c for c in categories if c.lower() == "solana ecosystem"
    ]
    for cat in ordered:
        peer_cat = client.category_id(cat)
        if peer_cat:
            break
    if peer_cat:
        try:
            peers = client.markets(category=peer_cat, per_page=50)
            rows = [r for r in (peers.data or []) if r.get("id") != coin_id]
            rows.sort(key=lambda r: r.get("market_cap") or 0, reverse=True)
            m.peers = rows[:6]
            m.peer_category = peer_cat
            m.sources.append(f"Category peers ({peer_cat}): {peers.cite()}")
        except ApiError as e:
            m.gaps.append(f"peer data unavailable: {e}")

    # Flags
    if m.holders.get("is_honeypot"):
        gt = m.holders.get("gt_score")
        reserve_now = m.pools.get("total_reserve_usd") or 0
        authorities_clean = (
            m.holders.get("mint_authority") is None
            and m.holders.get("freeze_authority") is None
            and "mint_authority" in m.holders
        )
        if gt is not None and gt >= 80 and reserve_now >= 1_000_000 and authorities_clean:
            m.holders["honeypot_conflict"] = True
            m.flags.append(
                Flag(
                    "amber",
                    f"CoinGecko token info flags is_honeypot=true, but that conflicts with its own GT score ({gt:.1f}/100), {fmt_usd(reserve_now)} of pool liquidity, and renounced mint/freeze authorities. GeckoTerminal's honeypot detector false-positives on some established tokens; do not trust either signal alone — verify sellability with a small test trade.",
                )
            )
        else:
            m.flags.append(Flag("red", "CoinGecko token info flags this token as a honeypot (is_honeypot=true): buys may succeed while sells are blocked."))
    dev_pct = m.holders.get("developer_holding_pct")
    if dev_pct is not None:
        try:
            if float(dev_pct) >= 20:
                m.flags.append(Flag("amber", f"Developer wallet holds {float(dev_pct):.1f}% of supply (CoinGecko token info)."))
        except (TypeError, ValueError):
            pass
    if m.holders.get("mint_authority"):
        m.flags.append(Flag("red", f"Mint authority is active ({m.holders['mint_authority']}): supply can be inflated."))
    if m.holders.get("freeze_authority"):
        m.flags.append(Flag("red", f"Freeze authority is active ({m.holders['freeze_authority']}): token accounts can be frozen."))
    top10 = m.holders.get("top10_share")
    if top10 is not None and top10 > 0.5:
        m.flags.append(Flag("amber", f"Top-10 accounts hold {top10:.1%} of supply (includes pool/treasury accounts; verify before acting)."))
    reserve = m.pools.get("total_reserve_usd")
    if reserve is not None and reserve < 100_000:
        m.flags.append(Flag("amber", f"Thin DEX liquidity: total pool reserves {fmt_usd(reserve)}; exits may slip."))
    if m.pools.get("top_share") is not None and m.pools["top_share"] > 0.8:
        m.flags.append(Flag("info", f"Liquidity is concentrated: top pool holds {m.pools['top_share']:.0%} of reserves."))
    if fdv and mcap and fdv > 3 * mcap:
        m.flags.append(Flag("amber", f"FDV {fmt_usd(fdv)} is {fdv / mcap:.1f}× market cap: large future unlock overhang."))
    if change24 is not None and abs(change24) >= 20:
        m.flags.append(Flag("info", f"Large 24h move ({fmt_pct(change24)}): see the `why` command for a sourced explanation."))
    if not m.flags:
        m.flags.append(Flag("green", "No structural red flags found in the checked data."))

    m.score = score_memo(m)
    return m


def render_memo(m: MemoData) -> str:
    s = m.snapshot
    lines: list[str] = []
    lines.append(f"# Due-Diligence Memo: {m.name} ({m.symbol})")
    lines.append("")
    lines.append(f"Generated {m.generated_at} by Long-Tail Scout. Every figure below is copied from a cited API/RPC response; nothing is estimated or predicted. Not financial advice.")
    lines.append("")
    lines.append(f"**Verdict:** {verdict(m.score, any(f.level == 'red' for f in m.flags))}")
    if m.score.get("total") is not None:
        lines.append(f"**Rubric score:** {m.score['total']}/{m.score['max_possible']} (components in the scorecard; unscored components mean source data was unavailable, listed under Gaps).")
    lines.append("")
    lines.append("## Snapshot")
    lines.append("")
    lines.append("| Metric | Value |")
    lines.append("|---|---|")
    lines.append(f"| Price | {fmt_price(s.get('price_usd'))} |")
    lines.append(f"| Market cap (rank #{s.get('market_cap_rank') or 'n/a'}) | {fmt_usd(s.get('market_cap_usd'))} |")
    lines.append(f"| Fully diluted valuation | {fmt_usd(s.get('fdv_usd'))} |")
    lines.append(f"| 24h volume | {fmt_usd(s.get('volume_24h_usd'))} |")
    vmr = s.get("volume_mcap_ratio")
    lines.append(f"| Volume / market cap | {vmr:.3f} |" if vmr is not None else "| Volume / market cap | n/a |")
    lines.append(f"| 24h change | {fmt_pct(s.get('change_24h_pct'))} |")
    lines.append(f"| 7d change | {fmt_pct(s.get('change_7d_pct'))} |")
    lines.append(f"| Distance from ATH | {fmt_pct(s.get('ath_change_pct'))} |")
    if s.get("solana_mint"):
        lines.append(f"| Solana mint | `{s['solana_mint']}` |")
    if s.get("categories"):
        lines.append(f"| Categories | {', '.join(s['categories'][:5])} |")
    lines.append("")

    lines.append("## Liquidity (Solana DEX pools)")
    lines.append("")
    if m.pools.get("count"):
        lines.append(f"{m.pools['count']} pools, total reserves {fmt_usd(m.pools['total_reserve_usd'])}.")
        lines.append("")
        lines.append("| Pool | DEX | Reserves | 24h volume | Created |")
        lines.append("|---|---|---|---|---|")
        for p in m.pools["top"]:
            lines.append(
                f"| {p['name']} | {p['dex'] or 'n/a'} | {fmt_usd(p['reserve_usd'])} | {fmt_usd(p['volume_24h_usd'])} | {(p['created_at'] or 'n/a')[:10]} |"
            )
    else:
        lines.append("No pool data returned for this mint.")
    lines.append("")

    lines.append("## Holders & authorities (Solana RPC)")
    lines.append("")
    h = m.holders
    if h.get("supply_ui") is not None:
        lines.append(f"- Circulating supply (RPC): {h['supply_ui']:,.2f} (decimals {h.get('decimals')})")
    if h.get("holder_count") is not None:
        lines.append(f"- Holder count (CoinGecko): {h['holder_count']:,}")
    if h.get("top10_share") is not None:
        src = h.get("top10_source", "solana-rpc")
        top1 = f"; largest single account {h['top1_share']:.1%}" if h.get("top1_share") is not None else ""
        lines.append(f"- Top-10 holders: {h['top10_share']:.1%} of supply (source: {src}){top1}. Note: top holders include DEX pool vaults and treasuries, so raw concentration overstates insider control — check the addresses before concluding.")
    if h.get("gt_score") is not None:
        details = h.get("gt_score_details") or {}
        detail_txt = ", ".join(f"{k} {v}" for k, v in details.items())
        lines.append(f"- GeckoTerminal score: {h['gt_score']:.1f}/100 ({detail_txt})")
    if h.get("is_honeypot") is not None:
        if h.get("honeypot_conflict"):
            lines.append("- Honeypot check (CoinGecko): FLAGGED, but conflicts with GT score/liquidity/authorities — see Risk flags")
        else:
            lines.append(f"- Honeypot check (CoinGecko): {'FLAGGED' if h['is_honeypot'] else 'not flagged'}")
    if "mint_authority" in h:
        lines.append(f"- Mint authority: {h['mint_authority'] or 'renounced (none)'}")
    if "freeze_authority" in h:
        lines.append(f"- Freeze authority: {h['freeze_authority'] or 'renounced (none)'}")
    if h.get("largest_accounts"):
        lines.append("- Largest accounts:")
        for a in h["largest_accounts"]:
            share = (a["ui_amount"] / h["supply_ui"]) if h.get("supply_ui") else None
            share_txt = f" ({share:.1%})" if share is not None else ""
            lines.append(f"  - `{a['address']}` — {a['ui_amount']:,.2f}{share_txt}")
    if not h:
        lines.append("No on-chain holder data available.")
    lines.append("")

    if m.peers:
        lines.append(f"## Category peers ({m.peer_category})")
        lines.append("")
        lines.append("| Token | Market cap | 24h | 7d |")
        lines.append("|---|---|---|---|")
        for r in m.peers:
            lines.append(
                f"| {r.get('name')} ({(r.get('symbol') or '').upper()}) | {fmt_usd(r.get('market_cap'))} | {fmt_pct(r.get('price_change_percentage_24h_in_currency'))} | {fmt_pct(r.get('price_change_percentage_7d_in_currency'))} |"
            )
        peer_moves = [
            r.get("price_change_percentage_24h_in_currency")
            for r in m.peers
            if r.get("price_change_percentage_24h_in_currency") is not None
        ]
        if peer_moves:
            lines.append("")
            lines.append(f"Peer median 24h move: {fmt_pct(statistics.median(peer_moves))} across {len(peer_moves)} peers shown.")
        lines.append("")

    lines.append("## Risk flags")
    lines.append("")
    for f in m.flags:
        lines.append(f"- [{f.level.upper()}] {f.text}")
    lines.append("")

    lines.append("## Scorecard (transparent rubric)")
    lines.append("")
    lines.append("| Component | Score | Basis |")
    lines.append("|---|---|---|")
    caps = {"liquidity": 25, "concentration": 25, "authorities": 25, "activity": 15, "data": 10}
    for name, part in m.score["parts"].items():
        sc = f"{part['score']}/{caps[name]}" if part["score"] is not None else "not scored"
        lines.append(f"| {name} | {sc} | {part['note']} |")
    lines.append("")

    if m.gaps:
        lines.append("## Data gaps")
        lines.append("")
        for g in m.gaps:
            lines.append(f"- {g}")
        lines.append("")

    lines.append("## Sources")
    lines.append("")
    for src in m.sources:
        lines.append(f"- {src}")
    lines.append("")
    lines.append("Data provided by CoinGecko (https://www.coingecko.com/en/api) and Solana mainnet RPC. This memo is an automated summary of public market/on-chain data, not financial advice.")
    return "\n".join(lines) + "\n"

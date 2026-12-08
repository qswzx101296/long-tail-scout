"""Move explainer and daily long-tail brief.

The explainer only claims a driver when the data shows one (volume spike,
category-wide move, trending presence, fresh pools). Otherwise it says the
move looks idiosyncratic on available data — grounded honesty over a
plausible story.
"""

from __future__ import annotations

import statistics
from datetime import datetime, timezone

from .client import ApiError, CoinGeckoClient
from .memo import fmt_pct, fmt_price, fmt_usd, resolve_coin


def _hourly_stats(chart: dict) -> dict:
    prices = chart.get("prices") or []
    volumes = chart.get("total_volumes") or []
    if len(prices) < 2:
        return {}
    now_ms = prices[-1][0]
    day_ago = now_ms - 24 * 3600 * 1000
    week_ago = now_ms - 7 * 24 * 3600 * 1000
    last24 = [p for p in prices if p[0] >= day_ago]
    vol24 = [v[1] for v in volumes if v[0] >= day_ago]
    vol_prior = [v[1] for v in volumes if week_ago <= v[0] < day_ago]
    peak = max(last24, key=lambda p: p[1]) if last24 else None
    trough = min(last24, key=lambda p: p[1]) if last24 else None
    return {
        "points_24h": len(last24),
        "peak_24h": peak,
        "trough_24h": trough,
        "volume_24h_sum": sum(vol24) if vol24 else None,
        "volume_prior_daily_avg": (sum(vol_prior) / 6) if vol_prior else None,
    }


def explain_move(client: CoinGeckoClient, query: str) -> str:
    coin_id, coin = resolve_coin(client, query)
    c = coin.data or {}
    md = c.get("market_data") or {}
    name = c.get("name") or coin_id
    symbol = (c.get("symbol") or "").upper()
    change24 = md.get("price_change_percentage_24h")
    price = (md.get("current_price") or {}).get("usd")

    sources = [f"Coin profile & market data: {coin.cite()}"]
    lines = [
        f"# Why did {name} ({symbol}) move?",
        "",
        f"Generated {coin.fetched_at} by Long-Tail Scout. Drivers are claimed only where cited data supports them.",
        "",
        f"**24h change: {fmt_pct(change24)}** · Price now {fmt_price(price)}",
        "",
    ]

    drivers: list[str] = []
    chart = client.market_chart(coin_id, days=7)
    sources.append(f"Price/volume history: {chart.cite()}")
    stats = _hourly_stats(chart.data or {})
    if stats.get("volume_24h_sum") and stats.get("volume_prior_daily_avg"):
        ratio = stats["volume_24h_sum"] / stats["volume_prior_daily_avg"]
        if ratio >= 2:
            drivers.append(
                f"Volume spike: last-24h volume {fmt_usd(stats['volume_24h_sum'])} is {ratio:.1f}× the prior-6-day daily average {fmt_usd(stats['volume_prior_daily_avg'])} — the move came with real flow, not a thin-book drift."
            )
        elif ratio <= 0.5:
            drivers.append(
                f"Volume dried up: last-24h volume {fmt_usd(stats['volume_24h_sum'])} is {ratio:.1f}× the prior-6-day daily average {fmt_usd(stats['volume_prior_daily_avg'])} — the move happened on thin flow and may not hold."
            )
        else:
            drivers.append(
                f"Volume was unremarkable: last-24h {fmt_usd(stats['volume_24h_sum'])} vs prior-6-day daily average {fmt_usd(stats['volume_prior_daily_avg'])} ({ratio:.1f}×)."
            )
    if stats.get("peak_24h") and stats.get("trough_24h"):
        peak_t = datetime.fromtimestamp(stats["peak_24h"][0] / 1000, tz=timezone.utc).strftime("%H:%M UTC")
        trough_t = datetime.fromtimestamp(stats["trough_24h"][0] / 1000, tz=timezone.utc).strftime("%H:%M UTC")
        drivers.append(
            f"24h range: high {fmt_price(stats['peak_24h'][1])} at {peak_t}, low {fmt_price(stats['trough_24h'][1])} at {trough_t}."
        )

    # Category context
    categories = [cat for cat in (c.get("categories") or []) if cat]
    slug = client.category_id(categories[0]) if categories else None
    if slug:
        try:
            peers = client.markets(category=slug, per_page=50)
            sources.append(f"Category peers ({slug}): {peers.cite()}")
            moves = [
                r.get("price_change_percentage_24h_in_currency")
                for r in (peers.data or [])
                if r.get("id") != coin_id
                and r.get("price_change_percentage_24h_in_currency") is not None
            ]
            if moves and change24 is not None:
                med = statistics.median(moves)
                if abs(med) >= 3 and (med > 0) == (change24 > 0):
                    drivers.append(
                        f"Category-wide move: median peer in '{categories[0]}' moved {fmt_pct(med)} over 24h across {len(moves)} peers — {symbol} largely rode its category."
                    )
                elif abs(change24) >= 10 and abs(med) < 3:
                    drivers.append(
                        f"Idiosyncratic vs category: '{categories[0]}' peers' median 24h move was only {fmt_pct(med)} across {len(moves)} peers, while {symbol} moved {fmt_pct(change24)} — the driver is token-specific, not sector flow."
                    )
        except ApiError:
            pass

    # Trending presence
    try:
        trending = client.trending()
        sources.append(f"Trending list: {trending.cite()}")
        trending_ids = [
            (item.get("item") or {}).get("id")
            for item in ((trending.data or {}).get("coins") or [])
        ]
        if coin_id in trending_ids:
            drivers.append(
                f"Attention spike: {symbol} is on CoinGecko's trending list right now (position {trending_ids.index(coin_id) + 1} of {len(trending_ids)})."
            )
    except ApiError:
        pass

    # Fresh pools
    mint = (c.get("platforms") or {}).get("solana")
    if mint:
        try:
            pools = client.onchain_token_pools("solana", mint)
            sources.append(f"DEX pools: {pools.cite()}")
            rows = (pools.data or {}).get("data") or []
            now = datetime.now(timezone.utc)
            fresh = []
            for row in rows:
                created = (row.get("attributes") or {}).get("pool_created_at")
                if not created:
                    continue
                try:
                    dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
                except ValueError:
                    continue
                if (now - dt).total_seconds() < 48 * 3600:
                    fresh.append((row.get("attributes") or {}).get("name") or row.get("id"))
            if fresh:
                drivers.append(
                    f"New liquidity: {len(fresh)} pool(s) created in the last 48h ({', '.join(fresh[:3])}) — fresh pools often coincide with listing-driven flow."
                )
        except ApiError:
            pass

    lines.append("## What the data supports")
    lines.append("")
    if drivers:
        for d in drivers:
            lines.append(f"- {d}")
    else:
        lines.append("- No driver could be confirmed from price, volume, category, trending, or pool data. On available data the move looks idiosyncratic (e.g., a single large holder, off-platform news, or social flow CoinGecko does not measure).")
    lines.append("")
    lines.append("## Sources")
    lines.append("")
    for s in sources:
        lines.append(f"- {s}")
    lines.append("")
    lines.append("Data provided by CoinGecko (https://www.coingecko.com/en/api). Automated summary of public data, not financial advice.")
    return "\n".join(lines) + "\n"


def daily_brief(client: CoinGeckoClient, min_rank: int = 101, top_n: int = 5) -> str:
    """Screen the Solana ecosystem for long-tail movers worth a closer look."""
    markets = client.markets(category="solana-ecosystem", per_page=250)
    rows = markets.data or []
    generated = markets.fetched_at

    long_tail = [
        r
        for r in rows
        if (r.get("market_cap_rank") or 0) >= min_rank
        and r.get("price_change_percentage_24h_in_currency") is not None
        and (r.get("market_cap") or 0) > 0
    ]

    def vol_ratio(r: dict) -> float:
        mc = r.get("market_cap") or 0
        vol = r.get("total_volume") or 0
        return vol / mc if mc else 0.0

    movers = sorted(
        long_tail,
        key=lambda r: abs(r.get("price_change_percentage_24h_in_currency") or 0),
        reverse=True,
    )[:top_n]
    liquid = sorted(long_tail, key=vol_ratio, reverse=True)[:top_n]

    lines = [
        "# Solana Long-Tail Daily Brief",
        "",
        f"Generated {generated} by Long-Tail Scout from {len(rows)} Solana-ecosystem markets ({len(long_tail)} long-tail, rank ≥ {min_rank}). Figures are cited below; run `scout memo <token>` for full due diligence on any name.",
        "",
        "## Biggest 24h movers (long-tail)",
        "",
        "| Token | Rank | Price | 24h | 7d | Vol/Mcap | Market cap |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in movers:
        lines.append(
            f"| {r.get('name')} ({(r.get('symbol') or '').upper()}) | #{r.get('market_cap_rank')} | {fmt_price(r.get('current_price'))} | {fmt_pct(r.get('price_change_percentage_24h_in_currency'))} | {fmt_pct(r.get('price_change_percentage_7d_in_currency'))} | {vol_ratio(r):.3f} | {fmt_usd(r.get('market_cap'))} |"
        )
    lines += [
        "",
        "## Most active by volume/market-cap",
        "",
        "| Token | Rank | 24h | Vol/Mcap | Market cap |",
        "|---|---|---|---|---|",
    ]
    for r in liquid:
        lines.append(
            f"| {r.get('name')} ({(r.get('symbol') or '').upper()}) | #{r.get('market_cap_rank')} | {fmt_pct(r.get('price_change_percentage_24h_in_currency'))} | {vol_ratio(r):.3f} | {fmt_usd(r.get('market_cap'))} |"
        )
    lines += [
        "",
        "## Sources",
        "",
        f"- Solana-ecosystem markets: {markets.cite()}",
        "",
        "Data provided by CoinGecko (https://www.coingecko.com/en/api). Automated summary of public data, not financial advice.",
    ]
    return "\n".join(lines) + "\n"

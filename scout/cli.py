"""Long-Tail Scout CLI.

Usage:
  scout memo <token>     Full due-diligence memo (markdown)
  scout why <token>      Sourced explanation of the token's 24h move
  scout brief            Daily Solana long-tail movers brief
  scout ping             Check CoinGecko API connectivity

<token> accepts a CoinGecko coin id (e.g. raydium), a symbol (RAY),
or a name. Output goes to stdout, or to --out FILE.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .client import ApiError, CoinGeckoClient
from .memo import build_memo, render_memo
from .movers import daily_brief, explain_move
from .solana import SolanaRpc


def _load_dotenv() -> None:
    for candidate in (Path(".env"), Path(__file__).resolve().parent.parent / ".env"):
        if candidate.exists():
            for line in candidate.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip())
            return


def main(argv: list[str] | None = None) -> int:
    _load_dotenv()
    parser = argparse.ArgumentParser(prog="scout", description="Long-Tail Scout — Solana token due-diligence agent")
    sub = parser.add_subparsers(dest="command", required=True)

    p_memo = sub.add_parser("memo", help="full due-diligence memo for a token")
    p_memo.add_argument("token")
    p_memo.add_argument("--out", help="write markdown to this file instead of stdout")

    p_why = sub.add_parser("why", help="explain a token's 24h move from cited data")
    p_why.add_argument("token")
    p_why.add_argument("--out", help="write markdown to this file instead of stdout")

    p_brief = sub.add_parser("brief", help="daily Solana long-tail movers brief")
    p_brief.add_argument("--min-rank", type=int, default=101)
    p_brief.add_argument("--top", type=int, default=5)
    p_brief.add_argument("--out", help="write markdown to this file instead of stdout")

    sub.add_parser("ping", help="check CoinGecko API connectivity")

    args = parser.parse_args(argv)
    client = CoinGeckoClient()

    try:
        if args.command == "ping":
            sourced = client.ping()
            print(f"CoinGecko API OK: {sourced.data} ({sourced.cite()})")
            return 0
        if args.command == "memo":
            memo = build_memo(client, SolanaRpc(), args.token)
            text = render_memo(memo)
        elif args.command == "why":
            text = explain_move(client, args.token)
        elif args.command == "brief":
            text = daily_brief(client, min_rank=args.min_rank, top_n=args.top)
        else:  # pragma: no cover
            parser.error("unknown command")
            return 2
    except ApiError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    except RuntimeError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    if getattr(args, "out", None):
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"wrote {args.out} ({len(text)} chars)")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Minimal Solana JSON-RPC client (stdlib only).

Used for the on-chain half of due diligence: token supply, largest-holder
concentration, and SPL mint authority inspection. The mint account layout
is parsed directly from base64 account data:

  offset 0   mintAuthority: COption<Pubkey>  (4-byte tag + 32-byte pubkey)
  offset 36  supply: u64 little-endian
  offset 44  decimals: u8
  offset 45  isInitialized: u8
  offset 46  freezeAuthority: COption<Pubkey> (4-byte tag + 32-byte pubkey)
"""

from __future__ import annotations

import base64
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone

RPC_URL = os.environ.get("SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com")
# Public fallbacks, tried in order when the primary throttles (HTTP 429).
RPC_FALLBACKS = [
    "https://solana-rpc.publicnode.com",
    "https://rpc.ankr.com/solana",
]

_B58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def b58encode(raw: bytes) -> str:
    if not raw:
        return ""
    zeros = 0
    for b in raw:
        if b == 0:
            zeros += 1
        else:
            break
    n = int.from_bytes(raw, "big")
    out = ""
    while n > 0:
        n, r = divmod(n, 58)
        out = _B58_ALPHABET[r] + out
    return "1" * zeros + out


@dataclass
class RpcSourced:
    result: object
    method: str
    fetched_at: str
    host: str = "api.mainnet-beta.solana.com"

    def cite(self) -> str:
        return f"Solana RPC `{self.method}` via {self.host} @ {self.fetched_at}"


@dataclass
class MintInfo:
    mint_authority: str | None
    freeze_authority: str | None
    supply_raw: int
    decimals: int
    initialized: bool


def parse_mint_account(data: bytes) -> MintInfo:
    if len(data) < 82:
        raise ValueError(f"mint account data too short: {len(data)} bytes")

    def coption_pubkey(offset: int) -> str | None:
        tag = int.from_bytes(data[offset : offset + 4], "little")
        if tag == 0:
            return None
        return b58encode(data[offset + 4 : offset + 36])

    return MintInfo(
        mint_authority=coption_pubkey(0),
        freeze_authority=coption_pubkey(46),
        supply_raw=int.from_bytes(data[36:44], "little"),
        decimals=data[44],
        initialized=bool(data[45]),
    )


class SolanaRpc:
    def __init__(self, url: str = RPC_URL, fallbacks: list[str] | None = None):
        self.urls = [url] + [u for u in (fallbacks if fallbacks is not None else RPC_FALLBACKS) if u != url]
        self._id = 0

    def call(self, method: str, params: list) -> RpcSourced:
        last_error: Exception | None = None
        for url in self.urls:
            for attempt in range(3):
                if attempt:
                    time.sleep(2 * attempt)
                try:
                    return self._call_once(url, method, params)
                except RuntimeError as e:
                    last_error = e
                    if "RPC error:" in str(e):
                        raise  # JSON-RPC payload error: same on every endpoint
                    # transport-level failure (429/403/5xx/timeout): retry, then next endpoint
            # endpoint exhausted: move to the next public RPC
        raise last_error  # type: ignore[misc]

    def _call_once(self, url: str, method: str, params: list) -> RpcSourced:
        self._id += 1
        body = json.dumps(
            {"jsonrpc": "2.0", "id": self._id, "method": method, "params": params}
        ).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=body,
            headers={"content-type": "application/json", "user-agent": "long-tail-scout/1.0"},
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"Solana RPC {method} failed: HTTP {e.code}") from e
        except urllib.error.URLError as e:
            raise RuntimeError(f"Solana RPC {method} failed: {e.reason}") from e
        except (TimeoutError, OSError) as e:
            raise RuntimeError(f"Solana RPC {method} failed: timeout ({e})") from e
        if "error" in payload:
            raise RuntimeError(f"Solana RPC {method} error: {payload['error']}")
        fetched_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        host = urllib.request.urlparse(url).netloc if hasattr(urllib.request, "urlparse") else url
        from urllib.parse import urlparse

        host = urlparse(url).netloc
        return RpcSourced(payload.get("result"), method, fetched_at, host)

    def token_supply(self, mint: str) -> RpcSourced:
        return self.call("getTokenSupply", [mint])

    def largest_accounts(self, mint: str) -> RpcSourced:
        return self.call("getTokenLargestAccounts", [mint])

    def mint_info(self, mint: str) -> tuple[MintInfo, RpcSourced]:
        sourced = self.call("getAccountInfo", [mint, {"encoding": "base64"}])
        value = (sourced.result or {}).get("value") or {}
        data_field = value.get("data") or []
        if not data_field:
            raise RuntimeError(f"mint account {mint} not found")
        raw = base64.b64decode(data_field[0])
        return parse_mint_account(raw), sourced

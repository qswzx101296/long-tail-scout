"""Fixture-based unit tests. No network, no API key required.

Run: python3 -m unittest discover -s tests -v
"""

import struct
import unittest

from scout.memo import MemoData, _pool_stats, fmt_pct, fmt_price, fmt_usd, render_memo, score_memo
from scout.movers import _hourly_stats
from scout.solana import b58encode, parse_mint_account


def make_mint(mint_auth: bytes | None, freeze_auth: bytes | None, supply: int, decimals: int) -> bytes:
    data = bytearray(82)
    if mint_auth is not None:
        data[0:4] = struct.pack("<I", 1)
        data[4:36] = mint_auth
    data[36:44] = struct.pack("<Q", supply)
    data[44] = decimals
    data[45] = 1
    if freeze_auth is not None:
        data[46:50] = struct.pack("<I", 1)
        data[50:82] = freeze_auth
    return bytes(data)


class TestBase58(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(b58encode(b""), "")

    def test_leading_zeros(self):
        self.assertEqual(b58encode(b"\x00\x00\x01"), "112")

    def test_known_vector(self):
        # "hello world" -> StV1DL6CwTryKyV (well-known base58 test vector)
        self.assertEqual(b58encode(b"hello world"), "StV1DL6CwTryKyV")


class TestMintParsing(unittest.TestCase):
    def test_renounced_authorities(self):
        info = parse_mint_account(make_mint(None, None, 1_000_000, 6))
        self.assertIsNone(info.mint_authority)
        self.assertIsNone(info.freeze_authority)
        self.assertEqual(info.supply_raw, 1_000_000)
        self.assertEqual(info.decimals, 6)
        self.assertTrue(info.initialized)

    def test_active_authorities(self):
        auth = bytes(range(32))
        info = parse_mint_account(make_mint(auth, auth, 42, 9))
        self.assertEqual(info.mint_authority, b58encode(auth))
        self.assertEqual(info.freeze_authority, b58encode(auth))
        self.assertEqual(info.supply_raw, 42)
        self.assertEqual(info.decimals, 9)

    def test_too_short(self):
        with self.assertRaises(ValueError):
            parse_mint_account(b"\x00" * 10)


class TestFormatting(unittest.TestCase):
    def test_usd(self):
        self.assertEqual(fmt_usd(None), "n/a")
        self.assertEqual(fmt_usd(2_500_000_000), "$2.50B")
        self.assertEqual(fmt_usd(3_400_000), "$3.40M")
        self.assertEqual(fmt_usd(12_300), "$12.3K")

    def test_price(self):
        self.assertEqual(fmt_price(1.23456), "$1.2346")
        self.assertEqual(fmt_price(0.00001234), "$0.00001234")

    def test_pct(self):
        self.assertEqual(fmt_pct(3.14159), "+3.14%")
        self.assertEqual(fmt_pct(-2.5), "-2.50%")


class TestPoolStats(unittest.TestCase):
    def test_aggregation(self):
        payload = {
            "data": [
                {
                    "id": "p1",
                    "attributes": {"name": "A/B", "reserve_in_usd": "300000", "volume_usd": {"h24": "50000"}, "pool_created_at": "2026-01-01T00:00:00Z"},
                    "relationships": {"dex": {"data": {"id": "raydium"}}},
                },
                {
                    "id": "p2",
                    "attributes": {"name": "A/C", "reserve_in_usd": "100000", "volume_usd": {"h24": None}},
                    "relationships": {"dex": {"data": {"id": "orca"}}},
                },
            ]
        }
        stats = _pool_stats(payload)
        self.assertEqual(stats["count"], 2)
        self.assertEqual(stats["total_reserve_usd"], 400000.0)
        self.assertEqual(stats["top"][0]["name"], "A/B")
        self.assertAlmostEqual(stats["top_share"], 0.75)

    def test_empty(self):
        stats = _pool_stats({"data": []})
        self.assertEqual(stats["count"], 0)
        self.assertIsNone(stats["top_share"])


class TestScoring(unittest.TestCase):
    def _memo(self, **kw) -> MemoData:
        m = MemoData(coin_id="test", name="Test", symbol="TST", generated_at="2026-12-08T00:00:00Z")
        m.pools = kw.get("pools", {"total_reserve_usd": 2_000_000})
        m.holders = kw.get(
            "holders",
            {"top10_share": 0.25, "mint_authority": None, "freeze_authority": None},
        )
        m.snapshot = kw.get(
            "snapshot", {"volume_mcap_ratio": 0.2, "data_completeness": 1.0}
        )
        return m

    def test_strong_token_scores_high(self):
        s = score_memo(self._memo())
        self.assertEqual(s["total"], 100)
        self.assertEqual(s["max_possible"], 100)

    def test_risky_token_scores_low(self):
        m = self._memo(
            pools={"total_reserve_usd": 5_000},
            holders={"top10_share": 0.85, "mint_authority": "Auth111", "freeze_authority": "Auth222"},
            snapshot={"volume_mcap_ratio": 0.002, "data_completeness": 0.5},
        )
        s = score_memo(m)
        self.assertLess(s["total"], 20)

    def test_missing_data_not_scored(self):
        m = self._memo(pools={}, holders={}, snapshot={})
        s = score_memo(m)
        self.assertIsNone(s["total"])


class TestHourlyStats(unittest.TestCase):
    def test_volume_ratio_inputs(self):
        now = 1_800_000_000_000
        prices = [[now - i * 3600_000, 1.0 + i * 0.01] for i in range(24 * 7, -1, -1)]
        volumes = [[now - i * 3600_000, 100.0] for i in range(24 * 7, -1, -1)]
        stats = _hourly_stats({"prices": prices, "total_volumes": volumes})
        self.assertEqual(stats["points_24h"], 25)
        self.assertAlmostEqual(stats["volume_24h_sum"], 2500.0)
        self.assertAlmostEqual(stats["volume_prior_daily_avg"], 2400.0)


class TestRender(unittest.TestCase):
    def test_render_contains_sources_and_disclaimer(self):
        m = MemoData(coin_id="raydium", name="Raydium", symbol="RAY", generated_at="2026-12-08T00:00:00Z")
        m.snapshot = {"price_usd": 1.5, "market_cap_usd": 400_000_000, "volume_mcap_ratio": 0.05, "data_completeness": 0.9}
        m.pools = {"count": 1, "total_reserve_usd": 5_000_000, "top": [{"name": "RAY/SOL", "dex": "raydium", "reserve_usd": 5_000_000, "volume_24h_usd": 100_000, "created_at": "2024-01-01T00:00:00Z"}], "top_share": 1.0}
        m.holders = {"top10_share": 0.4, "top1_share": 0.2, "mint_authority": None, "freeze_authority": None, "supply_ui": 300_000_000.0, "decimals": 6}
        m.sources = ["Coin profile & market data: `GET /coins/raydium` @ 2026-12-08T00:00:00Z"]
        m.score = score_memo(m)
        text = render_memo(m)
        self.assertIn("Due-Diligence Memo: Raydium (RAY)", text)
        self.assertIn("GET /coins/raydium", text)
        self.assertIn("not financial advice", text)
        self.assertIn("Scorecard", text)


if __name__ == "__main__":
    unittest.main()

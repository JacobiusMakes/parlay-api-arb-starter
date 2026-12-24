import asyncio
import io
import os
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

import httpx
import arb_screener as starter


def sample():
    return {"home_team": "Owls", "away_team": "Foxes", "market": "points", "profit_pct": 2.5,
            "side_a": {"bookmaker": "North", "bet": "over", "odds": 105},
            "side_b": {"bookmaker": "South", "bet": "under", "odds": 105}}


class StarterTest(unittest.TestCase):
    def test_no_dependency_first_run(self):
        run = subprocess.run([sys.executable, "-I", "-S", "arb_screener.py", "--example"],
                             env={"MIN_PROFIT_PCT": "unused"}, capture_output=True, text=True, check=True)
        self.assertIn("Fictional rehearsal", run.stdout)
        self.assertIn("2.50%", run.stdout)
        self.assertIn("North: over @ +105", run.stdout)

    def test_three_way_and_legacy(self):
        arb = sample()
        arb["side_c"] = {"bookmaker": "East", "bet": "draw", "odds": 340}
        self.assertIn("East: draw @ +340", starter._fmt_arb("soccer_epl", arb))
        del arb["side_a"], arb["side_b"], arb["side_c"]
        arb["legs"] = [{"bookmaker": {"title": "West"}, "outcome": "home", "price": -110, "stake_pct": 0.5},
                       {"book": "East", "name": "away", "price": 120}]
        self.assertIn("50.0% stake", starter._fmt_arb("basketball_nba", arb))

    def test_game_line_names_team_and_spread_number(self):
        arb = sample()
        arb["side_a"].update(selection="Owls")
        arb["side_b"].update(selection="Foxes")
        text = starter._fmt_arb("basketball_nba", arb)
        self.assertIn("North: Owls @ +105", text)
        self.assertIn("South: Foxes @ +105", text)
        arb["side_a"]["point"], arb["side_b"]["point"] = 1.5, -1.5
        text = starter._fmt_arb("icehockey_nhl", arb)
        self.assertIn("North: Owls +1.5 @ +105", text)
        self.assertIn("South: Foxes -1.5 @ +105", text)

    def test_three_way_names_the_teams(self):
        arb = sample()
        arb["side_a"]["bet"], arb["side_b"]["bet"] = "home", "draw"
        arb["side_c"] = {"bookmaker": "East", "bet": "away", "odds": 340}
        text = starter._fmt_arb("soccer_epl", arb)
        for line in ("North: Owls @ +105", "South: draw @ +105", "East: Foxes @ +340"):
            self.assertIn(line, text)

    def test_refusal_says_why_without_the_key(self):
        body = {"detail": {"error": "CREDIT_LIMIT_REACHED", "message": "No credits left for unit-only."}}
        _, code, _, err = self.run_scan(403, body)
        self.assertEqual(code, 1)
        self.assertIn("CREDIT_LIMIT_REACHED: No credits left for [key].", err)
        self.assertNotIn("unit-only", err)

    def test_free_empty_answer_and_credits_left(self):
        note = "No games for this sport right now, so this call is free."
        _, _, out, _ = self.run_scan(rows=[], headers={"x-charge-note": note, "x-requests-remaining": "990"})
        self.assertIn(f"basketball_nba: {note}", out)
        self.assertIn("990 credits left.", out)

    def test_date_and_price_age(self):
        arb = sample()
        arb["game_date"] = "2026-12-25"
        arb["side_a"]["age_seconds"] = 74.0
        text = starter._fmt_arb("basketball_nba", arb)
        self.assertIn("Foxes @ Owls (2026-12-25, UTC date)", text)
        self.assertIn("North: over @ +105 (seen 74 s ago)", text)
        # An evening game in the US is already the next day in UTC: show the time and the zone.
        arb["game_date"], arb["commence_time"] = "2026-12-26", "2026-12-26T03:30:00Z"
        self.assertIn("Foxes @ Owls (2026-12-26 03:30 UTC)", starter._fmt_arb("basketball_nba", arb))
        arb["commence_time"] = "2026-12-25T22:30:00-05:00"
        self.assertIn("(2026-12-26 03:30 UTC)", starter._fmt_arb("basketball_nba", arb))

    def run_scan(self, status=200, rows=None, once=True, headers=None):
        calls = []
        def handler(request):
            calls.append(request)
            if request.method == "POST":
                return httpx.Response(204)
            return httpx.Response(status, json=rows, headers=headers)
        original = httpx.AsyncClient
        def client(**kwargs):
            return original(transport=httpx.MockTransport(handler), **kwargs)
        env = {"SPORTS": "basketball_nba", "PARLAY_API_KEY": "unit-only",
               "DISCORD_WEBHOOK_URL": "https://notifications.invalid/fixture"}
        out, err = io.StringIO(), io.StringIO()
        # Stop a successful polling pass at its wait boundary.
        async def stop(unused): raise asyncio.CancelledError()
        with patch.dict(os.environ, env, clear=True), patch.object(httpx, "AsyncClient", client), \
                patch.object(asyncio, "sleep", stop), redirect_stdout(out), redirect_stderr(err):
            try:
                code = asyncio.run(starter.main_loop(once))
            except asyncio.CancelledError:
                code = None
        return calls, code, out.getvalue(), err.getvalue()

    def test_credential_scope_and_request_units(self):
        calls, _, out, _ = self.run_scan(rows=[sample()], once=False)
        self.assertEqual([r.method for r in calls], ["GET", "POST"])
        read, notification = calls
        self.assertEqual(str(read.url), "https://parlay-api.com/v1/sports/basketball_nba/arbitrage?minProfit=0.5")
        self.assertEqual(read.headers["x-api-key"], "unit-only")
        self.assertNotIn("x-api-key", notification.headers)
        self.assertNotIn(b"unit-only", notification.content)
        self.assertIn("2.50%", out)

    def test_one_shot_stays_local_and_empty_is_zero(self):
        calls, code, _, _ = self.run_scan(rows=[sample()])
        self.assertEqual(([r.method for r in calls], code), (["GET"], 0))
        _, code, out, _ = self.run_scan(rows=[])
        self.assertEqual(code, 0)
        self.assertIn("0 candidate(s) in successful responses", out)

    def test_refusal_and_invalid_array_remain_unknown(self):
        for status, rows in [(403, {}), (429, {}), (503, {}), (200, {}), (200, [{}])]:
            with self.subTest(status=status,rows=rows):
                calls, code, out, err = self.run_scan(status,rows)
                self.assertEqual(len(calls), 1)
                self.assertEqual(code, 1)
                self.assertIn("unknown", err)
                self.assertNotIn("1 successful", out)


if __name__ == "__main__":
    unittest.main()

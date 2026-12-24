#!/usr/bin/env python3
"""Rehearse with fictional data, run one keyed scan, or poll selected sports."""

from __future__ import annotations

import argparse
import asyncio
import math
import os
import sys
from datetime import datetime, timezone

DEFAULT_SPORTS = ("baseball_mlb,basketball_nba,icehockey_nhl,"
                  "americanfootball_nfl,mma_mixed_martial_arts,soccer_epl")


def _fmt_arb(sport_key: str, arb: dict) -> str:
    profit = arb["profit_pct"]
    if type(profit) not in (int, float) or not math.isfinite(profit):
        raise ValueError("Invalid profit_pct")
    lines = [f"[{sport_key}] {arb['away_team']} @ {arb['home_team']}",
             f"  Modelled return: {profit:.2f}%"]
    scope = [str(arb[k]) for k in ("market", "player", "line") if arb.get(k) is not None]
    if scope:
        lines.append("  " + " / ".join(scope))
    if "side_a" in arb or "side_b" in arb:
        sides = [arb["side_a"], arb["side_b"]]
        if "side_c" in arb:
            sides.append(arb["side_c"])
        for side in sides:
            # Game lines name the team in "selection"; "bet" is only over or under there.
            book, label, odds = side["bookmaker"], side.get("selection") or side["bet"], side["odds"]
            if label in ("home", "away"):  # home/draw/away legs: the event carries the team names
                label = arb.get(f"{label}_team") or label
            if not (isinstance(book, str) and book.strip() and isinstance(label, str) and label.strip()
                    and type(odds) in (int, float) and math.isfinite(odds) and abs(odds) >= 100):
                raise ValueError("Incomplete outcome side")
            point = side.get("point")
            if type(point) in (int, float):
                label = f"{label} {point:+g}"
            lines.append(f"    {book}: {label} @ {odds:+g}")
    else:
        legs = arb.get("legs") or arb.get("bets")
        if not isinstance(legs, list) or len(legs) < 2:
            raise ValueError("Expected outcome legs")
        for leg in legs:
            book = leg.get("book") or leg.get("bookmaker")
            if isinstance(book, dict):
                book = book.get("title")
            name = leg.get("outcome") or leg.get("name")
            price = leg.get("price") or leg.get("american_odds")
            if not (book and name and price):
                raise ValueError("Incomplete outcome leg")
            allocation = leg.get("stake_pct")
            split = f" ({allocation * 100:.1f}% stake)" if type(allocation) in (int, float) else ""
            lines.append(f"    {book}: {name} @ {price}{split}")
    if arb.get("is_exchange_anchored"):
        lines.append("  Includes an exchange quote. Check available size.")
    return "\n".join(lines)


def example():
    fixture = {
        "home_team": "Harbor Owls", "away_team": "Valley Foxes",
        "market": "player_points", "player": "J. Vale", "line": 17.5,
        "profit_pct": 2.5,
        "side_a": {"bookmaker": "North", "bet": "over", "odds": 105},
        "side_b": {"bookmaker": "South", "bet": "under", "odds": 105},
    }
    print("Fictional rehearsal. These teams, books and prices are invented.")
    print(_fmt_arb("basketball_nba", fixture))


async def scan_sport(api, sport, min_percent):
    """Return complete messages on success, including an empty list for zero candidates."""
    import httpx

    try:
        resp = await api.get(f"/v1/sports/{sport}/arbitrage", params={"minProfit": min_percent})
        resp.raise_for_status()
        rows = resp.json()
        if not isinstance(rows, list):
            raise ValueError("Expected a list")
        return [_fmt_arb(sport, row) for row in rows]
    except httpx.HTTPStatusError as err:
        # The status alone does not identify which plan, credit or access rule applied.
        print(f"{sport}: HTTP {err.response.status_code}. Candidate count unknown.", file=sys.stderr)
        if err.response.status_code in (401, 402, 403, 429):
            raise
    except (httpx.RequestError, ValueError, TypeError, KeyError, AttributeError):
        print(f"{sport}: request or response failed. Candidate count unknown.", file=sys.stderr)
    return None


async def _post_discord(client, url, content):
    import httpx

    try:
        resp = await client.post(url, json={"content": content[:1900], "allowed_mentions": {"parse": []}})
        resp.raise_for_status()
    except httpx.HTTPError:
        print("Discord notification failed.", file=sys.stderr)


async def main_loop(once=False):
    import httpx

    key = os.environ.get("PARLAY_API_KEY", "").strip()
    if not key:
        print("Set PARLAY_API_KEY for an account request, or run --example.", file=sys.stderr)
        return 1
    try:
        fraction = float(os.environ.get("MIN_PROFIT_PCT", "0.005"))
        min_percent = 100 * fraction
        interval = int(os.environ.get("POLL_INTERVAL_SECONDS", "60"))
        if not math.isfinite(min_percent) or min_percent < 0 or interval < 1:
            raise ValueError()
    except ValueError:
        print("Check MIN_PROFIT_PCT and POLL_INTERVAL_SECONDS.", file=sys.stderr)
        return 1
    sports = list(dict.fromkeys(s.strip() for s in os.environ.get("SPORTS", DEFAULT_SPORTS).split(",") if s.strip()))
    if not sports:
        print("Choose at least one sport with SPORTS.", file=sys.stderr)
        return 1
    webhook = "" if once else os.environ.get("DISCORD_WEBHOOK_URL", "")
    base_url = os.environ.get("PARLAY_API_URL", "https://parlay-api.com")
    async with httpx.AsyncClient(base_url=base_url, headers={"X-API-Key": key, "User-Agent": "parlay-api-arb-starter"}, timeout=15.0) as api:
        async with httpx.AsyncClient(timeout=15.0) as notifications:
            while True:
                # Stop scheduling new calls when an access, budget or rate refusal arrives.
                failed = 0
                total = 0
                for sport in sports:
                    try:
                        messages = await scan_sport(api, sport, min_percent)
                    except httpx.HTTPStatusError:
                        return 1
                    if messages is None:
                        failed += 1
                        continue
                    total += len(messages)
                    for msg in messages:
                        print(msg)
                    if webhook and messages:
                        await _post_discord(notifications, webhook, "\n".join(messages))
                ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
                print(f"[{ts}] {len(sports)-failed} successful sport request(s), {total} candidate(s) in successful responses, {failed} failed.")
                if once:
                    return int(bool(failed))
                await asyncio.sleep(interval)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--example", action="store_true", help="Print a fictional result without network access or dependencies.")
    mode.add_argument("--once", action="store_true", help="Scan the configured sports once and print locally.")
    args = parser.parse_args()
    if args.example:
        example()
    else:
        try:
            sys.exit(asyncio.run(main_loop(args.once)))
        except ModuleNotFoundError as err:
            if err.name != "httpx":
                raise
            sys.exit("Install the network client with python3 -m pip install -r requirements.txt.")
        except KeyboardInterrupt:
            print("Interrupted.")

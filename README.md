# ParlayAPI arbitrage research starter

**ParlayAPI account:** Free 1,000 credits a month, no card. Starter is $5 a month for 20,000 credits ([all plans](https://parlay-api.com/pricing)).

**First command**, from a clone, no key needed (fictional prices):

```sh
python3 arb_screener.py --example
```

Inspect the bookmaker, selection and quoted price behind a cross-book candidate. Start with a fictional basketball example, then choose whether to run an account-backed scan for your own project.

## Rehearse one candidate

[Use this repository as a template](https://github.com/JacobiusMakes/parlay-api-arb-starter/generate) or clone it. From the repository directory, run:

```sh
python3 arb_screener.py --example
```

The example uses only the Python standard library. North quotes over 17.5 player points at +105, and South quotes under 17.5 at +105. The program prints a modelled 2.50% return under the example’s prices. It makes no network requests.

For a real candidate, check the event, player, line, period and settlement rules on both sides. Prices, fees, available size and acceptance can change the result. A displayed percentage is a screening calculation.

## Run one private request

Use Python 3.10 or newer. Install the network dependency with `python3 -m pip install -r requirements.txt`. [Set up your own ParlayAPI key](https://parlay-api.com/signup?utm_source=github&utm_medium=starter&utm_campaign=arb_first_scan&utm_content=readme) and provide it in your local environment as `PARLAY_API_KEY`. Check [current plan access and credit rules](https://parlay-api.com/pricing) for the arbitrage route before running it.

```sh
SPORTS=basketball_nba python3 arb_screener.py --once
```

This sends one GET to `/v1/sports/basketball_nba/arbitrage`. An empty list is a successful zero-candidate scan. An HTTP refusal or unreadable response leaves the count unknown. One-shot output stays in your terminal.

## Continuous scans

Run `python3 arb_screener.py` with your key set to poll. The defaults select MLB, NBA, NHL, NFL, MMA and the English Premier League. Each pass makes one request per selected sport. Six sports at one pass per minute is about 8,640 requests per day before allowing for request time. Multiply the request count by the applicable route cost when budgeting.

| Variable | How it is used |
| --- | --- |
| `SPORTS` | Comma-separated full sport keys. |
| `MIN_PROFIT_PCT` | Fractional threshold. The default `0.005` sends `minProfit=0.5` in percentage points. |
| `POLL_INTERVAL_SECONDS` | Seconds to wait after one pass. Default 60. |
| `PARLAY_API_URL` | API origin, default `https://parlay-api.com`. Your key is sent to the configured origin. |
| `DISCORD_WEBHOOK_URL` | Optional notification destination during polling. Use only a destination authorized for your data. |

To configure a Discord notification, create a webhook in the intended channel’s integration settings and keep its URL private. The program uses a separate HTTP client for notifications. Review [data-use terms](https://parlay-api.com/terms) before displaying API-derived results to others.

[Source code license](LICENSE)

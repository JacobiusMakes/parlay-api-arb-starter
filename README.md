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

You need Python 3.9 or newer and your own ParlayAPI key ([free sign-up](https://parlay-api.com/signup?utm_source=github&utm_medium=starter&utm_campaign=arb_first_scan&utm_content=readme)). From the repository directory, in macOS or Linux (bash or zsh):

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
read -rs PARLAY_API_KEY && export PARLAY_API_KEY
```

The last line waits for you: paste the key and press Enter. It is not shown and does not go into your shell history. Then run one scan:

```sh
SPORTS=basketball_nba python arb_screener.py --once
```

This sends one GET to `/v1/sports/basketball_nba/arbitrage` with the key in a header. It costs 10 credits, and the Free plan includes this route ([plans and credit costs](https://parlay-api.com/pricing)). The last line shows how many credits you have left.

A scan can find nothing: `0 candidate(s)` is a successful answer. A call for a sport with no games for a day or more is usually free, and the answer then says so. If the API refuses the call, for example because the key is wrong or the credits are used up, the program prints the API's own message and stops. One-shot output stays in your terminal.

## Continuous scans

Run `python arb_screener.py` with your key set to poll. The defaults select college basketball, NBA, NHL, NFL, MMA and the English Premier League. Each pass makes one request per selected sport, 10 credits for each sport with games. The Free plan's 1,000 credits a month are 100 such requests: about 16 minutes of polling at the default interval if all six sports have games. The [sports list](https://parlay-api.com/v1/sports) gives every sport key and needs no account.

| Variable | How it is used |
| --- | --- |
| `SPORTS` | Comma-separated full sport keys, such as `basketball_nba,baseball_mlb`. |
| `MIN_PROFIT_PCT` | Fractional threshold. The default `0.005` sends `minProfit=0.5` in percentage points. |
| `POLL_INTERVAL_SECONDS` | Seconds to wait after one pass. Default 60. |
| `PARLAY_API_URL` | API origin, default `https://parlay-api.com`. Your key is sent to the configured origin. |
| `DISCORD_WEBHOOK_URL` | Optional notification destination during polling. Use only a destination authorized for your data. |

To configure a Discord notification, create a webhook in the intended channel’s integration settings and keep its URL private. The program uses a separate HTTP client for notifications. Review [data-use terms](https://parlay-api.com/terms) before displaying API-derived results to others.

[Source code license](LICENSE)

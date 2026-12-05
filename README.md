[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/doilpok/btc-ledger-bot/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/doilpok/btc-ledger-bot/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

# BTC Ledger Trading Bot

Entry for the make.fun bounty **"BTC Ledger: Trade 3 Assets, Keep the Most
BTC"** (`u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4`).

A deterministic Python trading bot that starts with 1 BTC of paper money and
trades ETH, SOL and RAY against BTC on 15-minute candles, scored on
final BTC × (1 − worst drawdown).

## Run

```sh
python3 main.py < candles.jsonl
```

- Reads one candle JSON per line on stdin, writes exactly one decision JSON
  per line on stdout (`{"action":"hold"}` or `{"action":"buy","pct":N}` /
  `{"action":"sell","pct":N}`), then exits when stdin closes.
- Python 3.13 (also runs on 3.12), standard library only, no network,
  no randomness, no clock reads — two runs on the same input are byte-identical.

## Strategy

Slow EMA trend-following per asset (fast 24 / slow 96 steps), up to ~33% of
total holdings per entry, exits on trend reversal, a 4% trailing stop, or a
3% hard stop. See [STRATEGY.md](STRATEGY.md) for the full decision rules.

## Results (practice window 2026-12-01 → 12-04, local replay)

- Score **1.0431 BTC** — final 1.0636 BTC, worst drawdown 1.92%, 5 trades.
- Downtrend stress test (time-reversed practice data): 0.9930 BTC,
  0.34% worst drawdown, 1 trade.

## Files

- `main.py` — the bot (single file, stdlib only)
- `STRATEGY.md` — how it decides
- `LICENSE` — MIT

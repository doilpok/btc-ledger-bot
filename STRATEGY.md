# STRATEGY.md — BTC Ledger trading bot

## One-line summary

Slow EMA trend-following per asset (fast 24 / slow 96 steps of 15 min), buying
up to ~33% of total holdings per asset on a confirmed uptrend and exiting on a
trend reversal, a 4% trailing stop, or a 3% hard stop — few trades, wide stops,
cash in a downtrend.

## How it decides

The bot reads one candle line per asset per 15-minute step (ETH, SOL, RAY,
prices in pBTC) and answers exactly one decision per line. It keeps, per asset:

- **Fast EMA (24 steps = 6 h) and slow EMA (96 steps = 24 h)** of the close price.
- **Its own ledger**: BTC balance, quantities held, and pending orders, replayed
  with the same integer math as the engine (0.3% fee, fills at the next
  candle's open), so it always knows its real position and free balance.
- **Peak close since entry** and the **entry fill price** for stop management.

### Entry (only when flat in that asset)

Buy when all of the following hold:

1. At least 96 steps have been seen (EMA warm-up; no trading on noise).
2. Fast EMA is above slow EMA by at least 0.2% (`fast > slow * 1.002`).
3. The close is not extended more than 5% above the slow EMA (no chasing).
4. The asset is not in its 8-step post-sell cooldown.
5. It is before step 272 (no new buys in the last ~4 hours; late orders have
   no time to pay back their fee).

Size: spend ≈ 33% of total holdings E. With three assets this deploys up to
~99% when all three trend up, but each entry is capped by the free BTC
balance, so a buy is never rejected for insufficient funds. The `pct` sent is
the integer percent that realises that spend (≥ 20, otherwise hold).

### Exit (when holding that asset)

Sell the whole position (`pct: 100`) when any of the following holds:

1. **Trend reversal**: fast EMA crosses below slow EMA.
2. **Trailing stop**: close falls 4% below the highest close since entry.
3. **Hard stop**: close falls 3% below the entry fill price.

After a sell, that asset is on cooldown for 8 steps to avoid whipsaw re-entry.

### What it deliberately does not do

- No use of `high`/`low` for decisions (fills and marks only use open/close).
- No volume (always 0 in this feed).
- No leverage, no shorting, no pyramiding into a position already held.
- No randomness, no wall-clock reads, no network, no environment access:
  the same input always produces the same output.

## Why this shape

The score is `final BTC × (1 − worst drawdown)`, so a single deep drawdown
costs as much as the gains. Each round trip costs 0.6% in fees plus one step
of fill lag, so the bot trades rarely (5 fills on the practice window) and
only on a slow, confirmed trend. In a downtrend the slow EMA keeps it in cash:
on the time-reversed practice window (a synthetic −9% downtrend) it made one
trade, finished at 0.996 BTC with a 0.34% worst drawdown.

## Practice-window result (local replay, 2026-12-01 → 12-04, 288 steps)

- Score **1.0431 BTC** (final 1.0636 BTC, worst drawdown 1.92%)
- 5 filled trades: buy RAY (step 122), buy ETH (151), sell RAY (179),
  buy RAY (233), buy SOL (238)
- Hold-only would score 1.0000 but is not prize-eligible (no trades).

## Parameters

| Parameter | Value | Meaning |
|---|---|---|
| fast_n / slow_n | 24 / 96 | EMA lengths in 15-min steps |
| buy_pct | 33 | target spend per entry, % of total holdings |
| min_gap | 0.002 | fast must exceed slow by 0.2% to buy |
| max_ext | 0.05 | skip buy if close > slow × 1.05 |
| trail | 0.04 | trailing stop, 4% below peak close since entry |
| hard_stop | 0.03 | hard stop, 3% below entry fill price |
| cooldown | 8 | steps after a sell before re-buying |
| no_buy_after | 272 | no new buys after step 272 |
| warmup | 96 | steps before the first buy is allowed |

Parameters were tuned on the practice window only, with the neighbour
sensitivity checked (adjacent EMA lengths score 1.00–1.04) and a reversed-window
stress test for downside behaviour. The final window (2026-12-11 → 12-14) is
unseen; the strategy is deliberately slow and defensive rather than fitted to
individual candles.

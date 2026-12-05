#!/usr/bin/env python3
"""BTC Ledger trading bot (make.fun btc-ledger/v1).

Strategy: per-asset EMA trend-following with trailing-stop / hard-stop exits.
Reads one candle JSON per line on stdin, answers exactly one decision JSON per line.
Fully deterministic: no randomness, no time, no I/O besides stdin/stdout.
"""
import sys
import json

# ---------------------------------------------------------------- parameters
PARAMS = {
    "fast_n": 24,       # fast EMA length (steps of 15 min)
    "slow_n": 96,       # slow EMA length
    "buy_pct": 33,      # target spend per entry, % of total holdings E
    "min_gap": 0.002,   # require fast > slow * (1 + min_gap) to buy
    "max_ext": 0.05,    # do not chase: skip buy if close > slow * (1 + max_ext)
    "trail": 0.04,      # trailing stop: sell if close < peak_since_entry * (1 - trail)
    "hard_stop": 0.03,  # hard stop: sell if close < entry_fill_price * (1 - hard_stop)
    "cooldown": 8,      # steps to wait after a sell before re-buying same asset
    "no_buy_after": 272,  # step index after which no new buys (288 steps total)
    "warmup": 96,       # steps before first buy allowed (EMA warm-up)
    "exit_cross": True,  # exit when fast EMA crosses below slow EMA
}

ASSETS = ("ETH", "SOL", "RAY")
SCALE = 10 ** 12
START_PBTC = 10 ** 12
FEE_NUM = 9970
FEE_DEN = 10000


def _value(qty, price):
    return qty * price // SCALE


class Bot:
    def __init__(self, params=None):
        self.p = dict(PARAMS)
        if params:
            self.p.update(params)
        self.step = -1            # current step index (increments when t changes)
        self.last_t = None
        # per-asset market state
        self.ema_f = {}
        self.ema_s = {}
        self.n_seen = {}
        self.peak = {}            # peak close since entry
        self.entry_price = {}     # fill open of current position
        self.cooldown_until = {}
        # own ledger (mirrors the engine's integer math exactly)
        self.balance = START_PBTC
        self.qty = {a: 0 for a in ASSETS}
        self.last_close = {a: 0 for a in ASSETS}
        self.pending = []         # (asset, 'buy'|'sell', spend_or_qty)

    # -- ledger ----------------------------------------------------------
    def _fill_pending_for(self, asset, open_price):
        """Process this asset's pending orders, which fill at this candle's open."""
        remaining = []
        for (a, kind, amount) in self.pending:
            if a != asset:
                remaining.append((a, kind, amount))
                continue
            if kind == "buy":
                spend = amount
                qty = (spend * FEE_NUM // FEE_DEN) * SCALE // open_price
                if qty == 0:
                    continue  # rejected at fill, takes no BTC
                self.balance -= spend
                self.qty[asset] += qty
                self.entry_price[asset] = open_price
                self.peak[asset] = open_price
            else:  # sell
                qty = min(amount, self.qty[asset])
                if qty == 0:
                    continue
                proceeds = _value(qty, open_price) * FEE_NUM // FEE_DEN
                self.balance += proceeds
                self.qty[asset] -= qty
                if self.qty[asset] == 0:
                    self.cooldown_until[asset] = self.step + self.p["cooldown"]
        self.pending = remaining

    def _equity(self):
        e = self.balance
        for a in ASSETS:
            if self.qty[a]:
                e += _value(self.qty[a], self.last_close[a])
        return e

    # -- decision --------------------------------------------------------
    def decide(self, line):
        asset = line["asset"]
        t = line["t"]
        open_p = int(line["open"])
        close_p = int(line["close"])
        if self.last_t is None or t != self.last_t:
            self.step += 1
            self.last_t = t
        p = self.p

        # 1. settle this asset's pending fills at this candle's open
        self._fill_pending_for(asset, open_p)
        self.last_close[asset] = close_p

        # 2. update EMAs on close
        n = self.n_seen.get(asset, 0) + 1
        self.n_seen[asset] = n
        if n == 1:
            self.ema_f[asset] = float(close_p)
            self.ema_s[asset] = float(close_p)
        else:
            kf = 2.0 / (p["fast_n"] + 1)
            ks = 2.0 / (p["slow_n"] + 1)
            self.ema_f[asset] = close_p * kf + self.ema_f[asset] * (1.0 - kf)
            self.ema_s[asset] = close_p * ks + self.ema_s[asset] * (1.0 - ks)

        holding = self.qty[asset] > 0
        if holding and close_p > self.peak.get(asset, 0):
            self.peak[asset] = close_p

        # 3. exits
        if holding:
            ef = self.ema_f[asset]
            es = self.ema_s[asset]
            if ((p["exit_cross"] and ef < es)
                    or close_p < self.peak[asset] * (1.0 - p["trail"])
                    or close_p < self.entry_price[asset] * (1.0 - p["hard_stop"])):
                E = self._equity()
                amt = (E * 100 // 100) * SCALE // close_p
                amt = min(amt, self.qty[asset])
                if amt > 0:
                    self.pending.append((asset, "sell", amt))
                return {"action": "sell", "pct": 100}
            return {"action": "hold"}

        # 4. entries
        if n < p["warmup"]:
            return {"action": "hold"}
        if self.step >= p["no_buy_after"]:
            return {"action": "hold"}
        if self.step < self.cooldown_until.get(asset, -1):
            return {"action": "hold"}
        ef = self.ema_f[asset]
        es = self.ema_s[asset]
        if ef <= es * (1.0 + p["min_gap"]):
            return {"action": "hold"}
        if close_p > es * (1.0 + p["max_ext"]):
            return {"action": "hold"}
        # size the buy: target buy_pct % of E, capped by free balance
        E = self._equity()
        spend = E * p["buy_pct"] // 100
        pending_spend = sum(amt for (a, k, amt) in self.pending if k == "buy")
        avail = self.balance - pending_spend
        if spend > avail:
            spend = avail
        if spend <= 0:
            return {"action": "hold"}
        pct = spend * 100 // E
        if pct < 20:
            return {"action": "hold"}
        if pct > 100:
            pct = 100
        self.pending.append((asset, "buy", spend))
        return {"action": "buy", "pct": pct}


def main():
    bot = Bot()
    out = sys.stdout
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except Exception:
            out.write('{"action":"hold"}\n')
            out.flush()
            continue
        try:
            ans = bot.decide(msg)
        except Exception:
            ans = {"action": "hold"}
        out.write(json.dumps(ans, separators=(",", ":")) + "\n")
        out.flush()


if __name__ == "__main__":
    main()

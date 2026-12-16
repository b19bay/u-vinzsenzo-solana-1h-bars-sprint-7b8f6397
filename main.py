#!/usr/bin/env python3
"""Cash-default dip/washout mean-reversion bot for bars-replay/v1.

Strategy, in one paragraph: sit in cash until an hourly close sits deep
under its rolling mean (or has washed out over six bars) and the latest
bar is already bouncing off the low. Buy a depth-tiered slice of equity, cap
total heat and per-name weight under the harness limit, allow one capped
scale-in tranche if the dip deepens, and leave on a take-profit, a stop,
or a time stop. An equity-drawdown brake halves new size early and halts
entries deeper still, so a falling forward window is survived in cash
rather than chased. Deterministic, standard library only, no files, no
network, no secrets: the same bars always produce the same orders.
"""

import json
import sys

# --- strategy parameters (tuned on the dev window, kept off the max) ---
MEAN_BARS = 24          # rolling-mean lookback for the dip measure
MIN_CLOSES = 10         # closes needed before the mean is trusted
DIP = 0.018             # buy when close is this far under the mean
WASHOUT = 0.055         # ... or down this much over six bars
BOUNCE = 0.008          # latest bar must already be bouncing this much
TIERS = (0.18, 0.22, 0.235)  # equity fraction by dip depth
TIER_STEPS = (0.007, 0.015)  # extra depth that earns the next tier
HEAT_CAP = 0.90         # max fraction of equity invested at once
MAX_POSITIONS = 5
WEIGHT_CEIL = 0.235     # per-name ceiling, safely under the 25% cap
SCALE_AT = 0.015        # scale in once when a position is this far under
SCALE_FRAC = 0.50       # tranche size as a fraction of the first buy
TAKE_PROFIT = 0.045
STOP_LOSS = -0.03
TIME_STOP = 24          # bars
COOLDOWN = 6            # bars to sit out a name after a stop-out
BRAKE_DD = 0.012        # halve new size past this equity drawdown
HALT_DD = 0.03          # stop opening past this equity drawdown
MAX_SLIPPAGE_BPS = 1000


class Bot:
    def __init__(self, hello):
        self.price_scale = {}
        self.qty_scale = {}
        for s in hello["symbols"]:
            self.price_scale[s["symbol"]] = 10 ** s["price_scale"]
            self.qty_scale[s["symbol"]] = 10 ** s["qty_scale"]
        self.quote_scale = 10 ** hello["capital"]["quote_scale"]
        self.max_weight = hello["caps"]["max_weight_bps"] / 10000.0
        self.closes = {s["symbol"]: [] for s in hello["symbols"]}
        self.opened_at = {}    # symbol -> seq first seen in the account
        self.scaled = set()    # symbols that already used their tranche
        self.cooldown = {}     # symbol -> seq before which not to re-enter
        self.peak_equity = None
        self.counter = 0

    def client_id(self, tag):
        self.counter += 1
        return "%s-%d" % (tag, self.counter)

    def on_batch(self, msg):
        seq = msg["seq"]
        last_close = {}
        for bar in msg["bars"]:
            sym = bar["symbol"]
            close = int(bar["c"]) / self.price_scale[sym]
            self.closes[sym].append(close)
            last_close[sym] = close

        account = msg["account"]
        cash = int(account["cash_quote_units"]) / self.quote_scale
        equity = int(account["equity_quote_units"]) / self.quote_scale
        if equity <= 0:
            return []
        if self.peak_equity is None or equity > self.peak_equity:
            self.peak_equity = equity
        drawdown = (self.peak_equity - equity) / self.peak_equity

        positions = {}
        for p in account["positions"]:
            sym = p["symbol"]
            qty = int(p["qty"]) / self.qty_scale[sym]
            cost = int(p["cost_quote_units"]) / self.quote_scale
            if qty <= 0:
                continue
            positions[sym] = {"qty": qty, "cost": cost,
                              "qty_raw": p["qty"],
                              "entry": cost / qty if qty else 0.0}
            if sym not in self.opened_at:
                self.opened_at[sym] = seq
        for sym in list(self.opened_at):
            if sym not in positions:
                del self.opened_at[sym]
                self.scaled.discard(sym)

        orders = []
        selling = set()
        heat = sum(q["qty"] * last_close[s] for s, q in positions.items()
                   if s in last_close) / equity

        # --- exits first: take-profit, stop, or time stop ---
        for sym in sorted(positions):
            if sym not in last_close:
                continue
            q = positions[sym]
            ret = last_close[sym] / q["entry"] - 1.0 if q["entry"] else 0.0
            held = seq - self.opened_at.get(sym, seq)
            if ret >= TAKE_PROFIT or ret <= STOP_LOSS or held >= TIME_STOP:
                orders.append({"side": "sell",
                               "client_id": self.client_id("x"),
                               "symbol": sym, "qty": q["qty_raw"],
                               "max_slippage_bps": MAX_SLIPPAGE_BPS})
                selling.add(sym)
                if ret <= STOP_LOSS:
                    self.cooldown[sym] = seq + COOLDOWN

        # --- one capped scale-in tranche per position ---
        for sym in sorted(positions):
            if sym in selling or sym in self.scaled or sym not in last_close:
                continue
            q = positions[sym]
            ret = last_close[sym] / q["entry"] - 1.0 if q["entry"] else 0.0
            if ret > -SCALE_AT:
                continue
            value = q["qty"] * last_close[sym]
            target = min(WEIGHT_CEIL * equity, q["cost"] * (1.0 + SCALE_FRAC))
            add = target - value
            if add < 50.0 or heat + add / equity > HEAT_CAP:
                continue
            if add > cash * 0.98:
                add = cash * 0.98
            if add < 50.0:
                continue
            orders.append({"side": "buy",
                           "client_id": self.client_id("a"),
                           "symbol": sym,
                           "notional_quote_units": str(int(add * self.quote_scale)),
                           "max_slippage_bps": MAX_SLIPPAGE_BPS})
            self.scaled.add(sym)
            heat += add / equity
            cash -= add

        # --- entries: deepest qualifying dip first ---
        if drawdown <= HALT_DD:
            size_mult = 0.5 if drawdown > BRAKE_DD else 1.0
            candidates = []
            for sym, closes in self.closes.items():
                if sym in positions or sym not in last_close:
                    continue
                if self.cooldown.get(sym, -1) >= seq:
                    continue
                if len(closes) < MIN_CLOSES:
                    continue
                window = closes[-MEAN_BARS:]
                mean = sum(window) / len(window)
                close = closes[-1]
                dip = 1.0 - close / mean
                wash = 1.0 - close / closes[-7] if len(closes) >= 7 else 0.0
                last_ret = close / closes[-2] - 1.0 if len(closes) >= 2 else 0.0
                if (dip >= DIP or wash >= WASHOUT) and last_ret >= BOUNCE:
                    candidates.append((max(dip, wash * 0.7), sym, dip))
            candidates.sort(reverse=True)
            open_count = len(positions) - len(selling)
            for _score, sym, dip in candidates:
                if open_count >= MAX_POSITIONS:
                    break
                if dip >= DIP + TIER_STEPS[1]:
                    tier = TIERS[2]
                elif dip >= DIP + TIER_STEPS[0]:
                    tier = TIERS[1]
                else:
                    tier = TIERS[0]
                amount = tier * equity * size_mult
                amount = min(amount, WEIGHT_CEIL * equity)
                if heat + amount / equity > HEAT_CAP:
                    amount = (HEAT_CAP - heat) * equity
                if amount > cash * 0.98:
                    amount = cash * 0.98
                if amount < 100.0:
                    continue
                orders.append({"side": "buy",
                               "client_id": self.client_id("b"),
                               "symbol": sym,
                               "notional_quote_units": str(int(amount * self.quote_scale)),
                               "max_slippage_bps": MAX_SLIPPAGE_BPS})
                heat += amount / equity
                cash -= amount
                open_count += 1
        return orders


def main():
    bot = None
    out = sys.stdout
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        msg = json.loads(line)
        kind = msg.get("type")
        if kind == "hello":
            bot = Bot(msg)
        elif kind == "batch" and bot is not None:
            orders = bot.on_batch(msg)
            out.write(json.dumps({"type": "reply", "seq": msg["seq"],
                                  "orders": orders}) + "\n")
            out.flush()
        elif kind == "done":
            break


if __name__ == "__main__":
    main()

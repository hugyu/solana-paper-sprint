import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

# Deterministic momentum bot for the bars-replay protocol.
# The hello message defines the universe and caps; each batch carries one
# bar per symbol; the orders returned for a batch fill at the next bar.
history = {}


def momentum(closes, lookback=12):
    if len(closes) <= lookback or closes[-lookback - 1] <= 0:
        return 0.0
    return closes[-1] / closes[-lookback - 1] - 1.0


def on_batch(state, batch):
    orders = []
    for bar in batch.get("bars") or []:
        symbol = bar.get("symbol")
        close = bar.get("c")
        if symbol and close:
            closes = history.setdefault(symbol, [])
            closes.append(float(close))
            del closes[:-24]
    if state.warming_up:
        return []
    # Sell held symbols whose momentum has rolled over. A sell order
    # carries qty (the held quantity), not a notional amount.
    for symbol in sorted(state.positions):
        if momentum(history.get(symbol, [])) < 0.0:
            orders.append(
                {
                    "side": "sell",
                    "symbol": symbol,
                    "qty": state.positions[symbol].qty,
                    "max_slippage_bps": 300,
                }
            )
    # Buy the strongest riser not already held, sized at 10% of cash.
    if state.cash > 0 and len(state.positions) < 3:
        best_symbol = None
        best_momentum = 0.03
        for symbol in sorted(history):
            if symbol in state.positions:
                continue
            value = momentum(history[symbol])
            if value > best_momentum:
                best_symbol = symbol
                best_momentum = value
        if best_symbol:
            orders.append(
                {
                    "side": "buy",
                    "symbol": best_symbol,
                    "notional_quote_units": state.cash * 10 // 100,
                    "max_slippage_bps": 300,
                }
            )
    cap = int(state.hello.get("caps", {}).get("max_orders_per_bar", 4))
    return orders[: max(0, min(cap, 4))]


makefun_bars.run(on_batch)

import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

# Simple deterministic momentum bot: track closes per symbol, buy strongest
# recent riser with a slice of cash, sell positions that fall below entry trend.
history = {}
held = {}

def on_batch(state, batch):
    orders = []
    try:
        bars = batch.get("bars") or []
        for b in bars:
            sym = b.get("symbol")
            close = b.get("c") or b.get("close")
            if sym and close:
                history.setdefault(sym, []).append(float(close))
                history[sym] = history[sym][-12:]
        if getattr(state, "warming_up", False):
            return []
        # Sell losers: position symbol whose 6-bar momentum turned negative
        positions = getattr(state, "positions", {}) or {}
        for sym in list(positions.keys()):
            h = history.get(sym, [])
            if len(h) >= 7 and h[-1] < h[-7] * 0.99:
                orders.append({"side": "sell", "symbol": sym,
                               "notional_quote_units": 10**12,
                               "max_slippage_bps": 300})
        # Buy strongest momentum symbol not held, 15% of cash, max 3 positions
        cash = int(getattr(state, "cash", 0) or 0)
        if cash > 0 and len(positions) < 3:
            best, best_mom = None, 0.02
            for sym, h in history.items():
                if sym in positions or len(h) < 7:
                    continue
                mom = h[-1] / h[-7] - 1
                if mom > best_mom:
                    best, best_mom = sym, mom
            if best:
                orders.append({"side": "buy", "symbol": best,
                               "notional_quote_units": cash * 15 // 100,
                               "max_slippage_bps": 300})
    except Exception as e:
        print(f"bot error: {e}", file=sys.stderr)
        return []
    return orders[:4]

makefun_bars.run(on_batch)

from datetime import datetime, timezone, timedelta
from collections import defaultdict
from hunter_score import calculate_score

def _num(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default

class TraderAnalyzer:
    def __init__(self, api):
        self.api = api

    async def analyze(self, address: str):
        fills = await self.api.user_fills(address)
        if not fills:
            return None
        now = datetime.now(timezone.utc)
        pnl_by_day = defaultdict(float)
        closed_pnls = []
        for fill in fills:
            ts = fill.get("time")
            if ts is None:
                continue
            try:
                dt = datetime.fromtimestamp(float(ts) / 1000, tz=timezone.utc)
            except (ValueError, TypeError, OSError):
                continue
            if dt < now - timedelta(days=90):
                continue
            # Closed PnL is reported on fills that reduce/close a position.
            closed = _num(fill.get("closedPnl"))
            if closed != 0:
                closed_pnls.append((dt, closed))
                pnl_by_day[dt.date().isoformat()] += closed

        pnl_7d = sum(p for dt, p in closed_pnls if dt >= now - timedelta(days=7))
        pnl_30d = sum(p for dt, p in closed_pnls if dt >= now - timedelta(days=30))
        pnl_90d = sum(p for dt, p in closed_pnls if dt >= now - timedelta(days=90))
        recent = [p for dt, p in closed_pnls if dt >= now - timedelta(days=30)]
        wins = sum(1 for p in recent if p > 0)
        losses = sum(1 for p in recent if p < 0)
        trades = wins + losses
        win_rate = (wins / trades * 100) if trades else 0.0

        # A true account-equity drawdown requires a complete equity time series.
        # Fill-level realized PnL alone is insufficient; report unavailable instead of inventing it.
        drawdown = None
        score, risk_label = calculate_score(
            pnl_30d=pnl_30d, pnl_90d=pnl_90d, trades=trades,
            win_rate=win_rate, drawdown=drawdown
        )
        return {
            "address": address.lower(), "pnl_7d": pnl_7d, "pnl_30d": pnl_30d,
            "pnl_90d": pnl_90d, "trades": trades, "win_rate": win_rate,
            "drawdown": drawdown, "score": score, "risk_label": risk_label,
            "updated_at": now.isoformat()
        }

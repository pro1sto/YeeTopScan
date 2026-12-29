import logging
from datetime import datetime, timezone

log = logging.getLogger("trader_hunter.scanner")

class TraderScanner:
    def __init__(self, db, analyzer):
        self.db = db
        self.analyzer = analyzer

    async def scan(self):
        api = self.analyzer.api
        rows = await api.leaderboard()
        addresses = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            # Support common public leaderboard row shapes; ignore unknown records.
            candidates = [row.get("ethAddress"), row.get("address"), row.get("user")]
            for address in candidates:
                if isinstance(address, str) and len(address) == 42 and address.startswith("0x"):
                    addresses.append(address.lower())
                    break
        addresses = list(dict.fromkeys(addresses))[:250]
        count = 0
        settings = self.db.get_settings()
        min_pnl = float(settings.get("min_pnl_30d", 10000))
        min_trades = int(settings.get("min_trades", 30))
        min_score = float(settings.get("min_score", 70))
        for address in addresses:
            try:
                result = await self.analyzer.analyze(address)
                if not result:
                    continue
                # Store all analyzed wallets; ranking filters are applied at presentation time.
                self.db.save_trader(result)
                count += 1
            except Exception as exc:
                log.warning("wallet %s skipped: %s", address, exc)
        return count

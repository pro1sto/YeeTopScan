import sqlite3
import json
from pathlib import Path

DEFAULTS = {
    "scan_interval_hours": "6",
    "min_pnl_30d": "10000",
    "min_trades": "30",
    "min_score": "70"
}

class Database:
    def __init__(self, path="trader_hunter.sqlite3"):
        self.path = str(path)

    def connect(self):
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    async def initialize(self):
        with self.connect() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS users(
                user_id INTEGER PRIMARY KEY, created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
            c.execute("""CREATE TABLE IF NOT EXISTS traders(
                address TEXT PRIMARY KEY, pnl_7d REAL, pnl_30d REAL, pnl_90d REAL,
                trades INTEGER, win_rate REAL, drawdown REAL, score REAL,
                risk_label TEXT, updated_at TEXT)""")
            c.execute("""CREATE TABLE IF NOT EXISTS settings(
                key TEXT PRIMARY KEY, value TEXT NOT NULL)""")
            for k, v in DEFAULTS.items():
                c.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (k, v))

    def add_user(self, user_id):
        with self.connect() as c:
            c.execute("INSERT OR IGNORE INTO users(user_id) VALUES(?)", (user_id,))

    def save_trader(self, t):
        with self.connect() as c:
            c.execute("""INSERT INTO traders VALUES(?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(address) DO UPDATE SET
                pnl_7d=excluded.pnl_7d,pnl_30d=excluded.pnl_30d,pnl_90d=excluded.pnl_90d,
                trades=excluded.trades,win_rate=excluded.win_rate,drawdown=excluded.drawdown,
                score=excluded.score,risk_label=excluded.risk_label,updated_at=excluded.updated_at""",
                (t["address"],t["pnl_7d"],t["pnl_30d"],t["pnl_90d"],t["trades"],
                 t["win_rate"],t["drawdown"],t["score"],t["risk_label"],t["updated_at"]))

    def top_traders(self, limit=10):
        settings = self.get_settings()
        min_pnl = float(settings.get("min_pnl_30d", 10000))
        min_trades = int(settings.get("min_trades", 30))
        min_score = float(settings.get("min_score", 70))
        with self.connect() as c:
            rows = c.execute(
                """SELECT * FROM traders
                   WHERE pnl_30d >= ? AND trades >= ? AND score >= ?
                   ORDER BY score DESC, pnl_30d DESC LIMIT ?""",
                (min_pnl, min_trades, min_score, limit)
            ).fetchall()
            return [dict(r) for r in rows]

    def get_settings(self):
        with self.connect() as c:
            return {r["key"]: r["value"] for r in c.execute("SELECT * FROM settings")}

    def set_setting(self, key, value):
        if key not in DEFAULTS:
            raise ValueError("Unknown setting")
        with self.connect() as c:
            c.execute("UPDATE settings SET value=? WHERE key=?", (str(value), key))

    def stats(self):
        with self.connect() as c:
            users = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            traders = c.execute("SELECT COUNT(*) FROM traders").fetchone()[0]
            last = c.execute("SELECT MAX(updated_at) FROM traders").fetchone()[0]
            return {"users": users, "traders": traders, "last_scan": last}

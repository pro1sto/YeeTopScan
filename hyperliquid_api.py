import aiohttp
from typing import Any

INFO_URL = "https://api.hyperliquid.xyz/info"

class HyperliquidClient:
    def __init__(self, timeout: int = 25):
        self.timeout = aiohttp.ClientTimeout(total=timeout)
        self.session = aiohttp.ClientSession(timeout=self.timeout)

    async def post(self, payload: dict) -> Any:
        async with self.session.post(INFO_URL, json=payload) as resp:
            resp.raise_for_status()
            return await resp.json(content_type=None)

    async def clearinghouse_state(self, address: str) -> dict:
        return await self.post({"type": " clearinghouseState".strip(), "user": address})

    async def user_fills(self, address: str) -> list:
        data = await self.post({"type": "userFills", "user": address})
        return data if isinstance(data, list) else []

    async def leaderboard(self) -> list:
        # Leaderboard is an auxiliary public stats endpoint; gracefully handle schema/network changes.
        url = "https://stats-data.hyperliquid.xyz/Mainnet/leaderboard"
        async with self.session.get(url) as resp:
            resp.raise_for_status()
            data = await resp.json(content_type=None)
        if isinstance(data, dict):
            for key in ("leaderboardRows", "rows", "leaderboard"):
                if isinstance(data.get(key), list):
                    return data[key]
        return data if isinstance(data, list) else []

    async def close(self):
        if not self.session.closed:
            await self.session.close()

import asyncio
from collections import defaultdict

from fastapi import WebSocket


class NotificationHub:
    def __init__(self):
        self.connections: dict[int, set[WebSocket]] = defaultdict(set)
        self.loop: asyncio.AbstractEventLoop | None = None

    async def connect(self, user_id: int, websocket: WebSocket):
        self.loop = asyncio.get_running_loop()
        await websocket.accept()
        self.connections[user_id].add(websocket)

    def disconnect(self, user_id: int, websocket: WebSocket):
        self.connections[user_id].discard(websocket)
        if not self.connections[user_id]:
            self.connections.pop(user_id, None)

    async def send_user(self, user_id: int, payload: dict):
        stale = set()
        for connection in self.connections.get(user_id, set()):
            try:
                await connection.send_json(payload)
            except Exception:
                stale.add(connection)
        for connection in stale:
            self.disconnect(user_id, connection)

    async def broadcast(self, payload: dict):
        for user_id in list(self.connections):
            await self.send_user(user_id, payload)

    def publish_user(self, user_id: int, payload: dict):
        if self.loop and self.loop.is_running():
            asyncio.run_coroutine_threadsafe(self.send_user(user_id, payload), self.loop)


hub = NotificationHub()

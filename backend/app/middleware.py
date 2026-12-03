from collections import defaultdict, deque
from time import monotonic

from fastapi import Request
from fastapi.responses import JSONResponse


class RequestLimiter:
    def __init__(self):
        self.events: dict[tuple[str, str], deque[float]] = defaultdict(deque)

    async def __call__(self, request: Request, call_next):
        if request.url.path.startswith("/api/"):
            now = monotonic()
            client = request.client.host if request.client else "unknown"
            key = (client, "login") if request.url.path == "/api/auth/login" else (client, "general")
            window, limit = (300, 10) if key[1] == "login" else (60, 120)
            events = self.events[key]
            while events and events[0] <= now - window:
                events.popleft()
            if len(events) >= limit:
                return JSONResponse(status_code=429, content={"detail": "Too many requests. Please retry shortly."}, headers={"Retry-After": str(window)})
            events.append(now)
            if len(self.events) > 5000:
                self.events = defaultdict(deque, {entry: values for entry, values in self.events.items() if values and values[-1] > now - 300})
        return await call_next(request)

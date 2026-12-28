import json
import asyncio
import logging
from typing import List, Dict, Any
from fastapi import WebSocket
import redis
from .config import settings

logger = logging.getLogger("trustcloud.realtime")


class RealtimeManager:
    """
    Manages WebSocket connections and Redis Pub/Sub event broadcasting (PRD F7).
    Pushes live on-chain events, trust score updates, share/revoke notifications, and alerts
    to all connected browser clients in under 2 seconds.
    """

    def __init__(self):
        self.active_connections: List[WebSocket] = []
        self.redis_client = None
        self.channel_name = "trustcloud:live_events"
        self._init_redis()

    def _init_redis(self):
        if not settings.REDIS_URL:
            self.redis_client = None
            logger.info("REDIS_URL not configured; using in-process WebSocket broadcast.")
            return
        try:
            self.redis_client = redis.Redis.from_url(
                settings.REDIS_URL, decode_responses=True, socket_connect_timeout=2
            )
            self.redis_client.ping()
        except Exception as exc:
            logger.info("Redis pub/sub fallback to in-process WebSocket broadcast (%s)", exc)
            self.redis_client = None

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    def publish_sync(self, event_payload: Dict[str, Any]):
        """Publishes an event to Redis Pub/Sub and schedules WebSocket broadcast."""
        serialized = json.dumps(event_payload, default=str)
        if self.redis_client:
            try:
                self.redis_client.publish(self.channel_name, serialized)
            except Exception:
                pass

        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self.broadcast(event_payload))
        except RuntimeError:
            pass

    async def broadcast(self, message: Dict[str, Any]):
        stale: List[WebSocket] = []
        for connection in list(self.active_connections):
            try:
                await connection.send_json(message)
            except Exception:
                stale.append(connection)
        for s in stale:
            self.disconnect(s)


realtime_manager = RealtimeManager()

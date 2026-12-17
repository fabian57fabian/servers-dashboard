import asyncio
import hashlib
from datetime import datetime, timedelta, timezone

from motor.motor_asyncio import AsyncIOMotorClient

MAX_FAILURES = 5
WINDOW_SECONDS = 15 * 60


def _now():
    return datetime.now(timezone.utc)


def attempt_key(username):
    """Normalized, fixed-size key so arbitrary usernames can't bloat the collection."""
    return hashlib.sha256(username.strip().lower().encode()).hexdigest()


class LoginAttemptsRepository:
    """Failed-login counters per username, shared across workers and restarts.

    Fixed window starting at the first failure; documents expire through a TTL index.
    """

    def __init__(self, mongo_uri, mongo_db, max_failures=MAX_FAILURES, window_seconds=WINDOW_SECONDS):
        if mongo_uri is None or mongo_db is None:
            raise ValueError("MONGODB_URI and MONGODB_DB environment variables must be set")

        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self.client = AsyncIOMotorClient(mongo_uri, tz_aware=True)
        self.database = self.client[mongo_db]
        self.collection_name = "login_attempts"
        self.collection = self.database[self.collection_name]

    async def wait_for_ready(self, timeout_seconds=30):
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout_seconds
        while True:
            try:
                await self.client.admin.command("ping")
                return
            except Exception:
                if loop.time() >= deadline:
                    raise
                await asyncio.sleep(1)

    async def initialize(self):
        await self.wait_for_ready()
        await self.collection.create_index("key", unique=True)
        await self.collection.create_index("expires_at", expireAfterSeconds=0)

    async def is_blocked(self, username):
        doc = await self.collection.find_one({"key": attempt_key(username), "expires_at": {"$gt": _now()}})
        return doc is not None and doc.get("count", 0) >= self.max_failures

    async def register_failure(self, username):
        now = _now()
        window_open = {"$gt": ["$expires_at", now]}
        # Single atomic upsert: increment inside the open window, otherwise start a new one
        await self.collection.update_one(
            {"key": attempt_key(username)},
            [
                {
                    "$set": {
                        "count": {"$cond": [window_open, {"$add": [{"$ifNull": ["$count", 0]}, 1]}, 1]},
                        "expires_at": {
                            "$cond": [window_open, "$expires_at", now + timedelta(seconds=self.window_seconds)]
                        },
                    }
                }
            ],
            upsert=True,
        )

    async def reset(self, username):
        await self.collection.delete_one({"key": attempt_key(username)})

    def close(self):
        self.client.close()

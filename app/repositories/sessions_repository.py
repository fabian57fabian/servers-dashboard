import asyncio
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from motor.motor_asyncio import AsyncIOMotorClient

LAST_SEEN_UPDATE_INTERVAL = timedelta(seconds=60)


def _now():
    return datetime.now(timezone.utc)


def hash_sid(sid):
    return hashlib.sha256(sid.encode()).hexdigest()


def is_session_active(doc, now, idle_timeout):
    """A session is valid until its absolute expiry, as long as it was seen within the idle timeout."""
    return doc["expires_at"] > now and doc["last_seen_at"] + timedelta(seconds=idle_timeout) > now


def should_touch(doc, now):
    return now - doc["last_seen_at"] >= LAST_SEEN_UPDATE_INTERVAL


class SessionsRepository:
    """Server-side sessions. The cookie carries an opaque random sid; only its SHA-256 is stored here."""

    def __init__(self, mongo_uri, mongo_db, max_age, idle_timeout):
        if mongo_uri is None or mongo_db is None:
            raise ValueError("MONGODB_URI and MONGODB_DB environment variables must be set")

        self.max_age = max_age
        self.idle_timeout = idle_timeout
        self.client = AsyncIOMotorClient(mongo_uri, tz_aware=True)
        self.database = self.client[mongo_db]
        self.collection_name = "sessions"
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
        await self.collection.create_index("sid_hash", unique=True)
        await self.collection.create_index("user_id")
        await self.collection.create_index("expires_at", expireAfterSeconds=0)

    async def create_session(self, user_id):
        """Returns the opaque sid to put in the cookie."""
        sid = secrets.token_urlsafe(32)
        now = _now()
        await self.collection.insert_one(
            {
                "sid_hash": hash_sid(sid),
                "user_id": user_id,
                "created_at": now,
                "last_seen_at": now,
                "expires_at": now + timedelta(seconds=self.max_age),
            }
        )
        return sid

    async def get_user_id(self, sid):
        """Returns the session's user id, or None when missing/expired. Refreshes last_seen_at (throttled)."""
        if not sid or not isinstance(sid, str):
            return None

        sid_hash = hash_sid(sid)
        doc = await self.collection.find_one({"sid_hash": sid_hash})
        if doc is None:
            return None

        now = _now()
        if not is_session_active(doc, now, self.idle_timeout):
            await self.collection.delete_one({"sid_hash": sid_hash})
            return None

        if should_touch(doc, now):
            await self.collection.update_one({"sid_hash": sid_hash}, {"$set": {"last_seen_at": now}})
        return doc["user_id"]

    async def delete_session(self, sid):
        if sid and isinstance(sid, str):
            await self.collection.delete_one({"sid_hash": hash_sid(sid)})

    async def delete_user_sessions(self, user_id):
        """Revokes every session of a user (e.g. on password change or user deletion)."""
        result = await self.collection.delete_many({"user_id": user_id})
        return result.deleted_count

    def close(self):
        self.client.close()

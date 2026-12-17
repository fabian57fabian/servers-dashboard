import asyncio
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

KEY_PREFIX = "mcp_"
MAX_NAME_LENGTH = 64
MAX_KEY_LENGTH = 256
LAST_USED_UPDATE_INTERVAL = timedelta(seconds=60)


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class McpKeysRepository:
    """Stores MCP API keys as SHA-256 hashes only: the plaintext is returned once, on create/rotate.

    Key format: `mcp_<id>.<secret>`; `<id>` is public and used for lookup. The secret is 256 random
    bits, so a plain fast hash is enough (no salt/stretching needed) and it doesn't depend on SECRET_KEY.
    """

    def __init__(self, mongo_uri, mongo_db):
        if mongo_uri is None or mongo_db is None:
            raise ValueError("MONGODB_URI and MONGODB_DB environment variables must be set")

        self.client = AsyncIOMotorClient(mongo_uri)
        self.database = self.client[mongo_db]
        self.collection_name = "mcp_api_keys"
        self.collection = self.database[self.collection_name]

    @staticmethod
    def _clean_key(doc):
        return {
            "id": doc["id"],
            "name": doc.get("name", ""),
            "key_hint": f"{KEY_PREFIX}{doc['id']}.…",
            "created_at": doc.get("created_at", ""),
            "created_by": doc.get("created_by", ""),
            "rotated_at": doc.get("rotated_at", ""),
            "last_used_at": doc.get("last_used_at", ""),
        }

    @staticmethod
    def _hash_secret(secret):
        return hashlib.sha256(secret.encode()).hexdigest()

    @staticmethod
    def _split_key(raw_key):
        if not raw_key or len(raw_key) > MAX_KEY_LENGTH or not raw_key.startswith(KEY_PREFIX):
            return None
        key_id, sep, secret = raw_key[len(KEY_PREFIX):].partition(".")
        if not sep or not key_id or not secret:
            return None
        return key_id, secret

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
        await self.collection.create_index("id", unique=True)
        await self.collection.create_index("name", unique=True)

    async def list_keys(self):
        keys = []
        async for doc in self.collection.find().sort("name", 1):
            keys.append(self._clean_key(doc))
        return keys

    async def create_key(self, name, created_by):
        """Returns (clean key, plaintext key). The plaintext is never stored."""
        normalized_name = (name or "").strip()
        if not normalized_name:
            raise ValueError("Key name is required")
        if len(normalized_name) > MAX_NAME_LENGTH:
            raise ValueError(f"Key name must be at most {MAX_NAME_LENGTH} characters")

        key_id = secrets.token_hex(6)
        secret = secrets.token_urlsafe(32)
        doc = {
            "id": key_id,
            "name": normalized_name,
            "key_hash": self._hash_secret(secret),
            "created_at": _now(),
            "created_by": created_by,
            "rotated_at": "",
            "last_used_at": "",
        }
        try:
            await self.collection.insert_one(doc)
        except DuplicateKeyError as exc:
            raise ValueError("A key with this name already exists") from exc
        return self._clean_key(doc), f"{KEY_PREFIX}{key_id}.{secret}"

    async def rotate_key(self, key_id):
        """Replaces the secret of an existing key (old value stops working immediately)."""
        secret = secrets.token_urlsafe(32)
        doc = await self.collection.find_one_and_update(
            {"id": key_id},
            {"$set": {"key_hash": self._hash_secret(secret), "rotated_at": _now(), "last_used_at": ""}},
            return_document=ReturnDocument.AFTER,
        )
        if doc is None:
            return None
        return self._clean_key(doc), f"{KEY_PREFIX}{key_id}.{secret}"

    async def delete_key(self, key_id):
        result = await self.collection.delete_one({"id": key_id})
        return result.deleted_count > 0

    async def verify_key(self, raw_key):
        parts = self._split_key(raw_key)
        if parts is None:
            return None
        key_id, secret = parts

        doc = await self.collection.find_one({"id": key_id})
        candidate = self._hash_secret(secret)
        if doc is None or not hmac.compare_digest(candidate, doc.get("key_hash", "")):
            return None

        threshold = (datetime.now(timezone.utc) - LAST_USED_UPDATE_INTERVAL).isoformat(timespec="seconds")
        await self.collection.update_one(
            {"id": key_id, "key_hash": doc["key_hash"], "last_used_at": {"$not": {"$gt": threshold}}},
            {"$set": {"last_used_at": _now()}},
        )
        return self._clean_key(doc)

    def close(self):
        self.client.close()

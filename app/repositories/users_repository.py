import asyncio
from datetime import datetime, timezone
from uuid import uuid4

from motor.motor_asyncio import AsyncIOMotorClient


class UsersRepository:
    def __init__(self, mongo_uri, mongo_db):
        if mongo_uri is None or mongo_db is None:
            raise ValueError("MONGODB_URI and MONGODB_DB environment variables must be set")

        self.client = AsyncIOMotorClient(mongo_uri)
        self.database = self.client[mongo_db]
        self.collection_name = "users"
        self.collection = self.database[self.collection_name]

    @staticmethod
    def _clean_user(doc):
        return {
            "id": doc["id"],
            "username": doc.get("username", ""),
            "role": doc.get("role", "user"),
            "created_at": doc.get("created_at", ""),
        }

    @staticmethod
    def _auth_user(doc):
        return {
            "id": doc["id"],
            "username": doc.get("username", ""),
            "role": doc.get("role", "user"),
            "password_hash": doc.get("password_hash", ""),
        }

    @staticmethod
    def _normalize_username(username):
        return username.strip()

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
        await self.collection.create_index("username", unique=True)

    async def list_users(self):
        users = []
        async for doc in self.collection.find().sort("username", 1):
            users.append(self._clean_user(doc))
        return users

    async def get_user_by_id(self, user_id):
        doc = await self.collection.find_one({"id": user_id})
        return self._clean_user(doc) if doc else None

    async def get_auth_user_by_username(self, username):
        normalized_username = self._normalize_username(username)
        doc = await self.collection.find_one({"username": normalized_username})
        return self._auth_user(doc) if doc else None

    async def create_user(self, username, password_hash, role="user"):
        normalized_username = self._normalize_username(username)
        if not normalized_username:
            raise ValueError("Username is required")
        if not password_hash:
            raise ValueError("Password hash is required")
        if role not in {"user", "admin"}:
            raise ValueError("Role must be either 'user' or 'admin'")

        existing_user = await self.collection.find_one({"username": normalized_username})
        if existing_user is not None:
            raise ValueError("Username already exists")

        doc = {
            "id": uuid4().hex,
            "username": normalized_username,
            "password_hash": password_hash,
            "role": role,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await self.collection.insert_one(doc)
        return self._clean_user(doc)

    async def update_password_hash(self, user_id, password_hash):
        await self.collection.update_one({"id": user_id}, {"$set": {"password_hash": password_hash}})

    async def seed_initial_admin(self, username, password_hash, role="admin"):
        if await self.collection.count_documents({}) > 0:
            return None

        if not username or not password_hash:
            return None

        return await self.create_user(username, password_hash, role=role)

    def close(self):
        self.client.close()
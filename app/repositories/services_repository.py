import asyncio
from uuid import uuid4

from motor.motor_asyncio import AsyncIOMotorClient
from pymongo.errors import DuplicateKeyError


class ServicesRepository:
    def __init__(self, mongo_uri, mongo_db):
        if mongo_uri is None or mongo_db is None:
            raise ValueError("MONGODB_URI and MONGODB_DB environment variables must be set")

        self.client = AsyncIOMotorClient(mongo_uri)
        self.database = self.client[mongo_db]
        self.collection_name = "services"
        self.collection = self.database[self.collection_name]

    @staticmethod
    def _clean_service(doc):
        return {
            "id": doc["id"],
            "name": doc.get("name", ""),
            "type": doc.get("type", "http"),
            "address": doc.get("address", ""),
            "description": doc.get("description", ""),
            "link": doc.get("link", ""),
            "tags": doc.get("tags", []),
        }

    @staticmethod
    def _normalize_service_type(service_type):
        normalized_type = (service_type or "").strip().lower()
        if normalized_type not in {"http", "tcp"}:
            raise ValueError("Service type must be either 'http' or 'tcp'")
        return normalized_type

    @staticmethod
    def _normalize_text(value):
        return (value or "").strip()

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
        # Ensure unique constraints for stable import/export and deduplication by name
        await self.collection.create_index("id", unique=True)
        await self.collection.create_index("name", unique=True)

    async def load_services(self):
        services = []
        async for doc in self.collection.find().sort("id", 1):
            services.append(self._clean_service(doc))
        return services

    async def save_services(self, services):
        await self.collection.delete_many({})
        if services:
            await self.collection.insert_many([self._clean_service(service) for service in services])

    async def get_service(self, service_id):
        doc = await self.collection.find_one({"id": service_id})
        return self._clean_service(doc) if doc else None

    async def create_service(self, name, service_type, address, description="", link="", tags=None):
        normalized_name = self._normalize_text(name)
        normalized_address = self._normalize_text(address)
        normalized_description = self._normalize_text(description)
        normalized_link = self._normalize_text(link)
        normalized_type = self._normalize_service_type(service_type)
        normalized_tags = tags if tags is not None else []

        if not normalized_name:
            raise ValueError("Service name is required")
        if not normalized_address:
            raise ValueError("Service address is required")

        doc = {
            "id": uuid4().hex,
            "name": normalized_name,
            "type": normalized_type,
            "address": normalized_address,
            "description": normalized_description,
            "link": normalized_link,
            "tags": normalized_tags,
        }
        await self.collection.insert_one(doc)
        return self._clean_service(doc)

    async def update_service(
        self,
        service_id,
        name,
        service_type,
        address,
        description="",
        link="",
        tags=None,
    ):
        normalized_name = self._normalize_text(name)
        normalized_address = self._normalize_text(address)
        normalized_description = self._normalize_text(description)
        normalized_link = self._normalize_text(link)
        normalized_type = self._normalize_service_type(service_type)
        normalized_tags = tags if tags is not None else []

        if not normalized_name:
            raise ValueError("Service name is required")
        if not normalized_address:
            raise ValueError("Service address is required")

        return await self.collection.update_one(
            {"id": service_id},
            {
                "$set": {
                    "name": normalized_name,
                    "type": normalized_type,
                    "address": normalized_address,
                    "description": normalized_description,
                    "link": normalized_link,
                    "tags": normalized_tags,
                }
            },
        )

    async def find_by_name(self, name: str):
        normalized_name = self._normalize_text(name)
        if not normalized_name:
            return None
        doc = await self.collection.find_one({"name": normalized_name})
        return self._clean_service(doc) if doc else None

    async def update_service_description(self, service_id, description):
        return await self.collection.update_one(
            {"id": service_id},
            {"$set": {"description": description}},
        )

    async def delete_service(self, service_id):
        return await self.collection.delete_one({"id": service_id})

    def close(self):
        self.client.close()
import asyncio

from motor.motor_asyncio import AsyncIOMotorClient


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
        }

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

    async def update_service_description(self, service_id, description):
        return await self.collection.update_one(
            {"id": service_id},
            {"$set": {"description": description}},
        )

    def close(self):
        self.client.close()
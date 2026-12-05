import os
from motor.motor_asyncio import AsyncIOMotorClient
from beanie import init_beanie
from app.models.user import User
from app.models.device import Device
from app.models.credential import Credential

async def init_db():
    mongo_uri = os.getenv("MONGODB_URI", "mongodb://localhost:27017/network_automation")
    client = AsyncIOMotorClient(mongo_uri)
    db_name = mongo_uri.rsplit("/", 1)[-1] or "network_automation"
    await init_beanie(database=client[db_name], document_models=[User, Device, Credential])

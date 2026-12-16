import os
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient

load_dotenv()
MONGO_URL = os.getenv("MONGO_URL")

# Подключаем MongoDB
client = AsyncIOMotorClient(MONGO_URL)
db = client.english_bot_db

# Выносим коллекции сюда, чтобы их мог импортировать любой файл
users_collection = db.users
words_collection = db.words
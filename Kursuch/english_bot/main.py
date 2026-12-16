import asyncio
import logging
import os
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from datetime import datetime

# Импортируем клавиатуру и обработчики
from keyboards.menu import get_main_menu
from handlers.learn import router as learn_router
from handlers.stats import router as stats_router
from handlers.dictionary import router as dict_router
from handlers.test import router as test_router
from handlers.settings import router as settings_router
from handlers.help import router as help_router
from handlers.admin import router as admin_router

# Импортируем базу данных из отдельного файла
from database import users_collection, words_collection

# Загружаем токены
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")

logging.basicConfig(level=logging.INFO)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# Подключаем обработчики
dp.include_router(learn_router)
dp.include_router(stats_router)
dp.include_router(dict_router)
dp.include_router(test_router)
dp.include_router(settings_router)
dp.include_router(admin_router)
dp.include_router(help_router)

# Функция для заливки начальных слов
async def init_words_db():
    count = await words_collection.count_documents({})
    if count == 0:
        initial_words = [
            {"en": "apple", "ru": "яблоко"},
            {"en": "dog", "ru": "собака"},
            {"en": "cat", "ru": "кошка"},
            {"en": "house", "ru": "дом"},
            {"en": "car", "ru": "машина"}
        ]
        await words_collection.insert_many(initial_words)
        print("База слов инициализирована 5 словами!")

# Функция, которая проверяет напоминания
async def check_reminders():
    now = datetime.now().strftime("%H:%M")
    # Ищем всех пользователей, у которых включены напоминания на это время
    cursor = users_collection.find({"reminder_enabled": True, "reminder_time": now})
    users = await cursor.to_list(length=100)
    
    for user in users:
        try:
            await bot.send_message(
                chat_id=user["telegram_id"],
                text="⏰ <b>Пора учить английский!</b>\n\nНажми /start, чтобы повторить слова.",
                parse_mode="HTML"
            )
        except Exception as e:
            print(f"Не удалось отправить сообщение {user['telegram_id']}: {e}")

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    user_id = message.from_user.id
    user_name = message.from_user.first_name

    user = await users_collection.find_one({"telegram_id": user_id})

    if not user:
        new_user = {
            "telegram_id": user_id,
            "name": user_name,
            "words_learned": 0,
            "reminder_enabled": False
        }
        await users_collection.insert_one(new_user)
        text = f"Привет, {user_name}! Я тебя запомнил. Давай учить английский!\n\nВыбери действие в меню ниже 👇"
    else:
        text = f"С возвращением, {user_name}!\n\nВыбери действие в меню ниже 👇"

    await message.answer(text, reply_markup=get_main_menu())

    

async def main():
    print("Бот запущен и подключен к MongoDB!")
    await init_words_db()
    
    # Запускаем планировщик
    scheduler = AsyncIOScheduler()
    # Проверять каждую минуту
    scheduler.add_job(check_reminders, "interval", minutes=1)
    scheduler.start()
    
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
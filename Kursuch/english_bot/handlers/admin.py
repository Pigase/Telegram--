from aiogram import Router, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.utils.keyboard import InlineKeyboardBuilder
from database import words_collection, users_collection
import os
from dotenv import load_dotenv

# Загружаем ID админа из .env
load_dotenv()
ADMIN_ID = int(os.getenv("ADMIN_ID", 0)) # Если не найдет, будет 0

router = Router()

class AddAdminWord(StatesGroup):
    waiting_for_en = State()
    waiting_for_ru = State()

@router.message(Command("addword"))
async def cmd_add_word(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        await message.answer("⛔ У тебя нет прав для этой команды.")
        return
    
    await message.answer("Введи английское слово:")
    await state.set_state(AddAdminWord.waiting_for_en)

@router.message(AddAdminWord.waiting_for_en)
async def process_en(message: types.Message, state: FSMContext):
    await state.update_data(en=message.text.strip())
    await message.answer("Теперь введи перевод на русский:")
    await state.set_state(AddAdminWord.waiting_for_ru)

@router.message(AddAdminWord.waiting_for_ru)
async def process_ru(message: types.Message, state: FSMContext):
    data = await state.get_data()
    en = data.get("en")
    ru = message.text.strip()
    
    await words_collection.insert_one({"en": en, "ru": ru})
    await message.answer(f"✅ Слово <b>{en} — {ru}</b> добавлено в общую базу!", parse_mode="HTML")
    await state.clear()

@router.message(Command("adminstats"))
async def cmd_stats(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("⛔ У тебя нет прав для этой команды.")
        return
    
    users_count = await users_collection.count_documents({})
    words_count = await words_collection.count_documents({})
    
    await message.answer(
        f"📊 <b>Статистика системы:</b>\n\n"
        f"👤 Пользователей: <b>{users_count}</b>\n"
        f"📚 Слов в базе: <b>{words_count}</b>",
        parse_mode="HTML"
    )
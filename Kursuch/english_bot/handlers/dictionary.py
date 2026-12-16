from aiogram import Router, types
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.utils.keyboard import InlineKeyboardBuilder
from database import users_collection, words_collection
from keyboards.menu import get_main_menu

router = Router()

class AddWordState(StatesGroup):
    waiting_for_english = State()
    waiting_for_russian = State()

# Обработчик кнопки "Мой словарь"
@router.callback_query(lambda c: c.data == "menu_dict")
async def show_dictionary(callback: types.CallbackQuery):
    await callback.answer()
    
    user = await users_collection.find_one({"telegram_id": callback.from_user.id})
    my_words = user.get("my_words", []) if user else []
    
    builder = InlineKeyboardBuilder()
    builder.button(text="➕ Добавить слово", callback_data="dict_add")
    builder.button(text="⬅️ В меню", callback_data="menu_back")
    builder.adjust(1)
    
    text = "📖 <b>Твой личный словарь:</b>\n\n"
    
    if not my_words:
        text += "Здесь пока пусто. Добавь свои первые слова!"
    else:
        for i, w in enumerate(my_words, 1):
            text += f"{i}. {w['en']} — {w['ru']}\n"
            
    await callback.message.edit_text(
        text=text,
        reply_markup=builder.as_markup(),
        parse_mode="HTML"
    )

# Обработчик кнопки "Добавить слово"
@router.callback_query(lambda c: c.data == "dict_add")
async def start_add_word(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer()
    await callback.message.edit_text("Введи английское слово (например, <b>banana</b>):", parse_mode="HTML")
    await state.set_state(AddWordState.waiting_for_english)

# Ловим английское слово
@router.message(AddWordState.waiting_for_english)
async def process_english_word(message: types.Message, state: FSMContext):
    await state.update_data(en_word=message.text.strip())
    await message.answer("Теперь введи перевод на русский (например, <b>банан</b>):", parse_mode="HTML")
    await state.set_state(AddWordState.waiting_for_russian)

# Ловим русский перевод, проверяем дубли во всех базах и сохраняем
@router.message(AddWordState.waiting_for_russian)
async def process_russian_word(message: types.Message, state: FSMContext):
    data = await state.get_data()
    en_word = data.get("en_word")
    ru_word = message.text.strip()

    user = await users_collection.find_one({"telegram_id": message.from_user.id})
    my_words = user.get("my_words", []) if user else []

    # 1. Проверка дублей в личном словаре
    for w in my_words:
        if w["en"].lower() == en_word.lower() and w["ru"].lower() == ru_word.lower():
            await message.answer(
                f"⚠️ Такая пара <b>{en_word} — {ru_word}</b> уже есть в твоём словаре!",
                reply_markup=get_main_menu(),
                parse_mode="HTML"
            )
            await state.clear()
            return

    # 2. Проверка дублей в общей базе слов
    existing_in_db = await words_collection.find_one({
        "en": {"$regex": f"^{en_word}$", "$options": "i"},
        "ru": {"$regex": f"^{ru_word}$", "$options": "i"}
    })
    if existing_in_db:
        await message.answer(
            f"⚠️ Такая пара <b>{en_word} — {ru_word}</b> уже есть в общей базе слов!",
            reply_markup=get_main_menu(),
            parse_mode="HTML"
        )
        await state.clear()
        return

    # 3. Сохраняем
    await users_collection.update_one(
        {"telegram_id": message.from_user.id},
        {"$push": {"my_words": {"en": en_word, "ru": ru_word}}}
    )

    await message.answer(
        f"✅ Слово <b>{en_word} — {ru_word}</b> добавлено в твой словарь!",
        reply_markup=get_main_menu(),
        parse_mode="HTML"
    )
    await state.clear()
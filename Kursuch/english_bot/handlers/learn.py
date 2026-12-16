import random
from aiogram import Router, types
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.utils.keyboard import InlineKeyboardBuilder
from database import words_collection, users_collection

router = Router()

class LearnState(StatesGroup):
    waiting_for_answer = State()

# Веса уровней
LEVEL_WEIGHTS = {
    0: 10,
    1: 6,
    2: 4,
    3: 2,
    4: 1
}

# Расстояние Левенштейна для проверки опечаток
def levenshtein(s1: str, s2: str) -> int:
    if len(s1) < len(s2):
        return levenshtein(s2, s1)
    if len(s2) == 0:
        return len(s1)
    previous_row = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row
    return previous_row[-1]

# Функция для показа случайного слова с учетом уровней
async def send_new_word(message: types.Message, user_id: int, state: FSMContext):
    user = await users_collection.find_one({"telegram_id": user_id})
    my_words = user.get("my_words", []) if user else []
    word_progress = user.get("word_progress", {}) if user else {}

    all_db_words = await words_collection.find().to_list(length=100)
    combined_words = []
    
    for w in all_db_words:
        combined_words.append({"en": w["en"], "ru": w["ru"]})
    for w in my_words:
        combined_words.append({"en": w["en"], "ru": w["ru"]})

    if not combined_words:
        await message.edit_text("Слов нет! Добавь слова через админку или словарь.")
        return

    # Достаем последнее показанное слово из FSM (если есть)
    fsm_data = await state.get_data()
    last_word = fsm_data.get("last_word")

    # Группируем слова по уровням
    groups = {0: [], 1: [], 2: [], 3: [], 4: []}
    for w in combined_words:
        lvl = word_progress.get(w["en"].lower(), 0)
        if lvl not in groups:
            lvl = 0
        # Пропускаем последнее слово, если в группе есть другие варианты
        groups[lvl].append(w)

    # Защита от повтора: если в группе есть другие слова, исключаем last_word
    for lvl in groups:
        if len(groups[lvl]) > 1:
            groups[lvl] = [w for w in groups[lvl] if w["en"] != last_word]

    # Оставляем только непустые группы
    non_empty_levels = [lvl for lvl, words in groups.items() if words]

    if not non_empty_levels:
        # Если всё исключили — берём вообще все слова
        for w in combined_words:
            lvl = word_progress.get(w["en"].lower(), 0)
            groups[lvl].append(w)
        non_empty_levels = [lvl for lvl, words in groups.items() if words]

    # Вес группы = вес уровня × количество слов в группе
    weights = [LEVEL_WEIGHTS[lvl] * len(groups[lvl]) for lvl in non_empty_levels]
    chosen_level = random.choices(non_empty_levels, weights=weights, k=1)[0]

    # Случайное слово внутри выбранного уровня
    word = random.choice(groups[chosen_level])
    
    direction = random.choice([True, False])
    
    await state.update_data(
        en=word["en"], 
        ru=word["ru"], 
        direction=direction,
        level=chosen_level,
        last_word=word["en"]
    )
    
    if direction:
        question_text = f"🇬🇧 Слово: <b>{word['en']}</b> (уровень {chosen_level})\n\nВведи перевод на русском:"
    else:
        question_text = f"🇷🇺 Слово: <b>{word['ru']}</b> (уровень {chosen_level})\n\nВведи перевод на английском:"
        
    builder = InlineKeyboardBuilder()
    builder.button(text="🤷 Не знаю", callback_data="dont_know_learn")
    
    await message.edit_text(
        text=question_text,
        reply_markup=builder.as_markup(),
        parse_mode="HTML"
    )
    await state.set_state(LearnState.waiting_for_answer)

# Обработчик "Учить слова"
@router.callback_query(lambda c: c.data == "menu_learn")
async def start_learning(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer()
    await send_new_word(callback.message, callback.from_user.id, state)

# Обработчик кнопки "Не знаю"
@router.callback_query(lambda c: c.data == "dont_know_learn")
async def process_dont_know(callback: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    en_word = data.get("en")
    ru_word = data.get("ru")
    direction = data.get("direction")
    level = data.get("level", 0)
    
    correct_display = ru_word if direction else en_word
    new_level = max(0, level - 1)
    
    user = await users_collection.find_one({"telegram_id": callback.from_user.id})
    word_progress = user.get("word_progress", {}) if user else {}
    word_progress[en_word.lower()] = new_level
    
    await users_collection.update_one(
        {"telegram_id": callback.from_user.id},
        {"$set": {"word_progress": word_progress}}
    )
    
    builder = InlineKeyboardBuilder()
    builder.button(text="➡️ Следующее слово", callback_data="menu_learn")
    builder.button(text="⬅️ В меню", callback_data="menu_back")
    builder.adjust(1)
    
    await callback.message.edit_text(
        text=f"🤷 <b>Не знаешь?</b>\n\nПравильный ответ: <b>{correct_display}</b>\nУровень понижен до <b>{new_level}</b>.",
        reply_markup=builder.as_markup(),
        parse_mode="HTML"
    )
    await state.clear()
    await callback.answer()

# Ловим текстовый ответ
@router.message(LearnState.waiting_for_answer)
async def process_answer(message: types.Message, state: FSMContext):
    data = await state.get_data()
    en_word = data.get("en")
    ru_word = data.get("ru")
    direction = data.get("direction")
    
    user_answer = message.text.strip().lower()
    
    if direction:
        correct_answer = ru_word.lower()
        correct_display = ru_word
    else:
        correct_answer = en_word.lower()
        correct_display = en_word

    if user_answer == correct_answer:
        is_correct = True
        typo = False
    elif levenshtein(user_answer, correct_answer) <= 1:
        is_correct = True
        typo = True
    else:
        is_correct = False
        typo = False

    user = await users_collection.find_one({"telegram_id": message.from_user.id})
    word_progress = user.get("word_progress", {}) if user else {}
    old_level = word_progress.get(en_word.lower(), 0)
    
    builder = InlineKeyboardBuilder()
    
    if is_correct:
        new_level = min(4, old_level + 1)
        word_progress[en_word.lower()] = new_level
        
        if old_level == 0:
            await users_collection.update_one(
                {"telegram_id": message.from_user.id},
                {"$inc": {"words_learned": 1}, "$set": {"word_progress": word_progress}}
            )
        else:
            await users_collection.update_one(
                {"telegram_id": message.from_user.id},
                {"$set": {"word_progress": word_progress}}
            )
            
        if typo:
            await message.answer(
                f"⚠️ <b>Вы опечатались, но это верно!</b>\n\nПравильно: <b>{correct_display}</b>\nУровень повышен до <b>{new_level}</b>.",
                parse_mode="HTML"
            )
        else:
            await message.answer(
                f"✅ <b>Верно!</b> Это {correct_display}.\nУровень повышен до <b>{new_level}</b>.",
                parse_mode="HTML"
            )
            
        builder.button(text="➡️ Следующее слово", callback_data="menu_learn")
        builder.button(text="⬅️ В меню", callback_data="menu_back")
        
    else:
        new_level = max(0, old_level - 1)
        word_progress[en_word.lower()] = new_level
        
        await users_collection.update_one(
            {"telegram_id": message.from_user.id},
            {"$set": {"word_progress": word_progress}}
        )
        
        await message.answer(
            f"❌ <b>Неверно.</b> Правильный ответ: <b>{correct_display}</b>\nУровень понижен до <b>{new_level}</b>.",
            parse_mode="HTML"
        )
        builder.button(text="➡️ Следующее слово", callback_data="menu_learn")
        builder.button(text="⬅️ В меню", callback_data="menu_back")

    builder.adjust(1)
    
    await message.answer(text="Что дальше?", reply_markup=builder.as_markup())
    # НЕ очищаем state полностью, чтобы сохранить last_word
    # Но сбрасываем состояние ожидания ответа
    await state.set_state(None)

# Обработчик возврата в меню
@router.callback_query(lambda c: c.data == "menu_back")
async def back_to_menu(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer()
    await state.clear()  # очищаем всё при выходе в меню
    from keyboards.menu import get_main_menu
    await callback.message.edit_text(
        text="Главное меню:",
        reply_markup=get_main_menu()
    )
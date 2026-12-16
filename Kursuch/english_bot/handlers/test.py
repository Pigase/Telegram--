import random
from aiogram import Router, types
from aiogram.utils.keyboard import InlineKeyboardBuilder
from bson.objectid import ObjectId
from database import words_collection, users_collection
from keyboards.menu import get_main_menu

router = Router()

user_tests = {}

async def start_test(message: types.Message, user_id: int):
    user_tests[user_id] = {
        "questions_left": 5,
        "correct": 0
    }
    await send_question(message, user_id)

async def send_question(message: types.Message, user_id: int):
    test = user_tests.get(user_id)
    if not test or test["questions_left"] <= 0:
        correct = test["correct"] if test else 0
        await message.edit_text(
            text=f"🏁 <b>Тест завершен!</b>\n\nПравильных ответов: <b>{correct} из 5</b>",
            reply_markup=get_main_menu(),
            parse_mode="HTML"
        )
        await users_collection.update_one(
            {"telegram_id": user_id},
            {"$inc": {"words_learned": correct}}
        )
        del user_tests[user_id]
        return

    cursor = words_collection.aggregate([{"$sample": {"size": 4}}])
    words = await cursor.to_list(length=4)
    
    if len(words) < 4:
        await message.edit_text("В базе слишком мало слов для теста (нужно минимум 4).")
        return

    correct_word = words[0]
    options = words
    random.shuffle(options)

    test["current_correct_ru"] = correct_word["ru"]
    
    builder = InlineKeyboardBuilder()
    for option in options:
        builder.button(
            text=option["ru"], 
            callback_data=f"answer_{option['_id']}_{correct_word['_id']}"
        )
    builder.adjust(2)

    await message.edit_text(
        text=f"🧠 <b>Вопрос {6 - test['questions_left']} из 5</b>\n\nКак переводится слово <b>{correct_word['en']}</b>?",
        reply_markup=builder.as_markup(),
        parse_mode="HTML"
    )

@router.callback_query(lambda c: c.data == "menu_test")
async def process_test_start(callback: types.CallbackQuery):
    await callback.answer()
    await start_test(callback.message, callback.from_user.id)

@router.callback_query(lambda c: c.data.startswith("answer_"))
async def process_answer(callback: types.CallbackQuery):
    await callback.answer()
    
    parts = callback.data.split("_")
    chosen_id = parts[1]
    correct_id = parts[2]
    
    user_id = callback.from_user.id
    test = user_tests.get(user_id)
    
    if not test:
        return

    is_correct = (chosen_id == correct_id)
    
    if is_correct:
        test["correct"] += 1
        result_text = "✅ Верно!"
    else:
        correct_word = await words_collection.find_one({"_id": ObjectId(correct_id)})
        result_text = f"❌ Неверно! Правильный ответ: <b>{correct_word['ru']}</b>"

    # Показываем результат в том же сообщении
    builder = InlineKeyboardBuilder()
    builder.button(text="➡️ Дальше", callback_data="next_question")
    
    await callback.message.edit_text(
        text=f"{result_text}\n\nОсталось вопросов: <b>{test['questions_left'] - 1}</b>",
        reply_markup=builder.as_markup(),
        parse_mode="HTML"
    )

    test["questions_left"] -= 1

@router.callback_query(lambda c: c.data == "next_question")
async def next_question(callback: types.CallbackQuery):
    await callback.answer()
    await send_question(callback.message, callback.from_user.id)

@router.callback_query(lambda c: c.data == "menu_back")
async def back_to_menu(callback: types.CallbackQuery):
    await callback.answer()
    await callback.message.edit_text(
        text="Главное меню:",
        reply_markup=get_main_menu()
    )
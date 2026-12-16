from aiogram import Router, types
from database import users_collection, words_collection
from keyboards.menu import get_main_menu

router = Router()

@router.callback_query(lambda c: c.data == "menu_stats")
async def process_stats(callback: types.CallbackQuery):
    await callback.answer()
    
    user_id = callback.from_user.id
    user = await users_collection.find_one({"telegram_id": user_id})
    
    if user:
        user_name = user.get("name", "Друг")
        word_progress = user.get("word_progress", {})
        my_words = user.get("my_words", [])
        
        # Всего слов в системе (общая база + личные)
        db_words_count = await words_collection.count_documents({})
        total_words = db_words_count + len(my_words)
        
        # Считаем распределение по уровням
        level_counts = {0: 0, 1: 0, 2: 0, 3: 0, 4: 0}
        for lvl in word_progress.values():
            if lvl in level_counts:
                level_counts[lvl] += 1
            else:
                level_counts[0] += 1
        
        # Слова, которых нет в word_progress — считаем как уровень 0
        studied_count = sum(level_counts.values())
        if total_words > studied_count:
            level_counts[0] += (total_words - studied_count)
        
        learned_total = level_counts[1] + level_counts[2] + level_counts[3] + level_counts[4]
        
        text = (
            f"📊 <b>Твой прогресс, {user_name}:</b>\n\n"
            f"📚 Всего слов в словаре: <b>{total_words}</b>\n"
            f"🏆 Выучено (уровни 1–4): <b>{learned_total}</b>\n\n"
            f"<b>Распределение по уровням:</b>\n"
            f"🆕 Уровень 0 (новые/ошибки): <b>{level_counts[0]}</b>\n"
            f"📈 Уровень 1: <b>{level_counts[1]}</b>\n"
            f"📈 Уровень 2: <b>{level_counts[2]}</b>\n"
            f"📈 Уровень 3: <b>{level_counts[3]}</b>\n"
            f"🏆 Уровень 4 (мастер): <b>{level_counts[4]}</b>\n\n"
            f"🔥 Текущий streak: <b>1 день</b>"
        )
    else:
        text = "Ошибка: пользователь не найден в базе."

    await callback.message.edit_text(
        text=text,
        reply_markup=get_main_menu(),
        parse_mode="HTML"
    )
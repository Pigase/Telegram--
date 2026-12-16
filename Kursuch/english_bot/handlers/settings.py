from aiogram import Router, types
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.utils.keyboard import InlineKeyboardBuilder
from database import users_collection
from keyboards.menu import get_main_menu

router = Router()

class SettingsState(StatesGroup):
    waiting_for_time = State()

@router.callback_query(lambda c: c.data == "menu_settings")
async def show_settings(callback: types.CallbackQuery):
    await callback.answer()
    user = await users_collection.find_one({"telegram_id": callback.from_user.id})
    reminder_time = user.get("reminder_time", "не установлено")
    reminder_enabled = user.get("reminder_enabled", False)
    
    status = "включено ✅" if reminder_enabled else "выключено ❌"
    
    builder = InlineKeyboardBuilder()
    builder.button(text="🕒 Установить время", callback_data="set_time")
    
    # Кнопка включения/выключения
    if reminder_enabled:
        builder.button(text="🔕 Отключить напоминания", callback_data="toggle_reminder")
    else:
        builder.button(text="🔔 Включить напоминания", callback_data="toggle_reminder")
        
    builder.button(text="⬅️ В меню", callback_data="menu_back")
    builder.adjust(1)
    
    await callback.message.edit_text(
        text=f"⚙️ <b>Настройки</b>\n\n"
             f"Текущее время напоминания: <b>{reminder_time}</b>\n"
             f"Статус: {status}",
        reply_markup=builder.as_markup(),
        parse_mode="HTML"
    )

# Обработчик переключения вкл/выкл
@router.callback_query(lambda c: c.data == "toggle_reminder")
async def toggle_reminder(callback: types.CallbackQuery):
    await callback.answer()
    user = await users_collection.find_one({"telegram_id": callback.from_user.id})
    current = user.get("reminder_enabled", False)
    new_state = not current
    
    await users_collection.update_one(
        {"telegram_id": callback.from_user.id},
        {"$set": {"reminder_enabled": new_state}}
    )
    
    # Обновляем экран настроек
    await show_settings(callback)

@router.callback_query(lambda c: c.data == "set_time")
async def ask_time(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer()
    await callback.message.edit_text("Введи время в формате <b>ЧЧ:ММ</b> (например, 19:00):", parse_mode="HTML")
    await state.set_state(SettingsState.waiting_for_time)

@router.message(SettingsState.waiting_for_time)
async def save_time(message: types.Message, state: FSMContext):
    time_str = message.text.strip()
    if len(time_str) == 5 and time_str[2] == ":":
        await users_collection.update_one(
            {"telegram_id": message.from_user.id},
            {"$set": {"reminder_time": time_str, "reminder_enabled": True}}
        )
        await message.answer(f"✅ Время напоминания установлено на <b>{time_str}</b>.", reply_markup=get_main_menu(), parse_mode="HTML")
        await state.clear()
    else:
        await message.answer("❌ Неверный формат. Попробуй еще раз (например, 19:00).")
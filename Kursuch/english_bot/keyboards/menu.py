from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

def get_main_menu() -> InlineKeyboardMarkup:
    """Создает и возвращает главное меню с кнопками."""
    
    # Создаем конструктор клавиатуры
    builder = InlineKeyboardBuilder()
    
    # Добавляем кнопки. 
    # Первое значение в скобках (text) - что написано на кнопке.
    # Второе (callback_data) - скрытый код, который бот получит, когда на нее нажмут.
    builder.button(text="📚 Учить слова", callback_data="menu_learn")
    builder.button(text="🧠 Пройти тест", callback_data="menu_test")
    builder.button(text="📖 Мой словарь", callback_data="menu_dict")
    builder.button(text="📊 Прогресс", callback_data="menu_stats")
    builder.button(text="⚙️ Настройки", callback_data="menu_settings")
    builder.button(text="❓ Помощь", callback_data="menu_help")
    
    # Выстраиваем кнопки в сетку: по 2 кнопки в ряд
    builder.adjust(2)
    
    return builder.as_markup()
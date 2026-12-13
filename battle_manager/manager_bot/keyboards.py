from aiogram.utils.keyboard import ReplyKeyboardBuilder
from aiogram.types import ReplyKeyboardMarkup


def get_cancel_keyboard() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.button(text="❌ Отмена")
    return builder.as_markup(resize_keyboard=True, one_time_keyboard=True)

def get_main_keyboard_by_user_role() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    
    builder.button(text="Новый Батл")
    builder.button(text="Закончить Батл")
    
    # builder.button(text="🏆 Зал славы")
    # builder.button(text="👤 Профиль")
    
    builder.adjust(1, 1)
    
    return builder.as_markup(resize_keyboard=True, one_time_keyboard=False)
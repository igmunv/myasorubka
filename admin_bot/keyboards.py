from aiogram.utils.keyboard import ReplyKeyboardBuilder, InlineKeyboardMarkup, InlineKeyboardBuilder
from aiogram.types import ReplyKeyboardMarkup


def get_main_sponsr_keyboard() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    
    builder.button(text="📁 Проекты")
    
    return builder.as_markup(resize_keyboard=True, one_time_keyboard=False)


def get_main_admin_keyboard() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    
    builder.button(text="🛂 Профили")
    builder.button(text="🛂 Проекты")
    builder.button(text="📢 Рассылка")
    builder.button(text="↩️ Отозвать")
    builder.button(text="📁 Проекты")
    
    builder.adjust(2, 2, 1)
    
    return builder.as_markup(resize_keyboard=True, one_time_keyboard=False)


def get_cancel_keyboard() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.button(text="❌ Отмена")
    return builder.as_markup(resize_keyboard=True, one_time_keyboard=True)

def get_yes_no_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    
    # Добавляем кнопки с callback_data для отслеживания нажатий
    builder.button(text="✅ Да", callback_data="confirm_yes")
    builder.button(text="❌ Нет", callback_data="confirm_no")
    
    # Располагаем их в один ряд (по 2 кнопки в строке)
    builder.adjust(2)
    
    return builder.as_markup()
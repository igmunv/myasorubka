import asyncio
import logging

from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message

from shared.db.conn import async_session_maker
from shared.db.models.section_click import SectionName
from shared.db.models.user import User, UserRole
from shared.db.requests.section_click import register_section_click

import texts.common as common


logger = logging.getLogger(__name__)


# Кнопки главного меню
MESSAGE_SECTIONS = {
    common.BTN_PROFILE: SectionName.PROFILE,
    common.BTN_SETTINGS: SectionName.SETTINGS,
    common.BTN_CATALOG: SectionName.CATALOG,
}


# Кнопки каталога
CATALOG_SECTIONS = {
    "ideas:home": SectionName.IDEAS,
    "catalog:projects": SectionName.PROJECTS,
    "catalog:mentorship": SectionName.MENTORSHIP,
    "catalog:partners": SectionName.PARTNERS,
    "catalog:chats": SectionName.CHATS,
    "catalog:battles": SectionName.BATTLES,
}


# Дополнительные точки входа
CALLBACK_SECTIONS = {
    "profile:settings": SectionName.SETTINGS,
}


# Кнопки, присутствующие в каталоге у обеих ролей
CATALOG_MARKERS = {
    "catalog:battles",
    "catalog:projects",
    "ideas:home",
    "catalog:partners",
}


class AnalyticsMiddleware(BaseMiddleware):
    """Собирает статистику нажатий на разделы бота."""

    @staticmethod
    def is_catalog_keyboard(callback: CallbackQuery) -> bool:
        """Проверяет, что нажатие произошло в главном меню каталога."""

        message = callback.message

        if not isinstance(message, Message):
            return False

        if not message.reply_markup:
            return False

        buttons = {
            button.callback_data
            for row in message.reply_markup.inline_keyboard
            for button in row
            if button.callback_data
        }

        return (
            CATALOG_MARKERS.issubset(buttons)
            and callback.data in buttons
        )

    def get_section(
        self,
        event: Message | CallbackQuery,
    ) -> SectionName | None:
        """Определяет раздел по нажатию пользователя."""

        if isinstance(event, Message):
            return MESSAGE_SECTIONS.get(event.text)

        if isinstance(event, CallbackQuery):
            if event.data in CALLBACK_SECTIONS:
                return CALLBACK_SECTIONS[event.data]

            if event.data in CATALOG_SECTIONS:
                if self.is_catalog_keyboard(event):
                    return CATALOG_SECTIONS[event.data]

        return None

    async def __call__(
        self,
        handler: Callable[
            [Message | CallbackQuery, dict[str, Any]],
            Awaitable[Any],
        ],
        event: Message | CallbackQuery,
        data: dict[str, Any],
    ) -> Any:

        user: User | None = data.get("user")

        if (
            user is None
            or user.role == UserRole.NEW
            or data.get("raw_state") is not None
        ):
            return await handler(event, data)

        section = self.get_section(event)

        if section is None:
            return await handler(event, data)

        role = user.role

        created_at = datetime.now(timezone.utc)

        # Сначала выполняем основной обработчик.
        result = await handler(event, data)

        # Затем записываем статистику.
        try:
            async with asyncio.timeout(2):
                async with async_session_maker() as session:
                    await register_section_click(
                        session=session,
                        section=section,
                        role=role,
                        created_at=created_at,
                    )

        except Exception:
            logger.warning(
                "Не удалось записать статистику раздела %s",
                section.value,
            )

        return result
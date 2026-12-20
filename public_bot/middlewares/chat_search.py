from contextlib import suppress
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from states import ChatsFindState


class ChatSearchMiddleware(BaseMiddleware):

    async def __call__(
        self,
        handler: Callable[[Message, dict[str, Any]], Awaitable[Any]],
        event: Message,
        data: dict[str, Any]
    ) -> Any:

        state: FSMContext | None = data.get("state")

        if state and data.get("raw_state") in {
            ChatsFindState.waiting_for_select_category.state,
            ChatsFindState.waiting_for_self_promo_allowed.state,
            ChatsFindState.waiting_for_member_count.state,
            ChatsFindState.waiting_for_activity.state,
        }:
            state_data = await state.get_data()

            search_message_id = state_data.get("search_message_id")

            await state.clear()

            data["raw_state"] = None

            if search_message_id:
                with suppress(TelegramBadRequest):
                    await event.bot.delete_message(
                        chat_id=event.chat.id,
                        message_id=search_message_id
                    )

        return await handler(event, data)
import project_selector

from shared.db.conn import async_session_maker

from shared.db.models.base import Base
from shared.db.models.project import Project
from shared.db.models.battle import Battle, BattleStatus

from shared.db.requests.battle import create_battle, get_latest_battle

from shared.services.broadcast import run_broadcast
from shared.services.tasks import start_background_task

from shared.utils.datetime import next_sunday_date
from shared.utils.bot import create_bot

from shared.config import config

from sqlalchemy.ext.asyncio import AsyncSession

from aiogram.types import LinkPreviewOptions

from datetime import datetime, time, UTC

import asyncio
import logging
import html


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s:%(lineno)d | %(message)s",
)


async def main():
    async with async_session_maker() as session:
        
        btl = await create(session)
        new_battle = btl["battle"]
        projects = btl["projects"]

        print()
        print(f"New Battle:\n\n{new_battle.id} - {new_battle.number}\n\n")
        
        for proj in projects:
            print(f"P | {proj.name} - {proj.subtitle}\nU | {proj.user.name} - {proj.user.username}\n\n")


async def create(db_session: AsyncSession, projs_info: dict = None) -> dict:

    if not projs_info:
        projs_info = await project_selector.select_battle_projects(db_session)

        if not projs_info:
            return None

    flag_category = projs_info["flag_category"]
    projects: list[Project] = projs_info["projects"]
    
    if len(projects) != 3:
        return None

    project_ids: int = [proj.id for proj in projects]

    latest_battle: Battle = await get_latest_battle(db_session)

    number = 1
    if latest_battle:
        number = latest_battle.number + 1

    sub_category = None if flag_category else projects[0].sub_category_id
    new_battle = await create_battle(db_session, number, projects[0].category_id, project_ids, sub_category_id=sub_category)

    if not new_battle:
        return None

    return {"battle": new_battle, "projects": projects}


async def build_battle_post_text(battle: Battle, projects: list[Project], sponsor_block: str = None, parse_html=True) -> str:
    
    base = (
        f"🥩 <b>МЯСОРУБКА #{battle.number}</b>"
        if parse_html
        else f"🥩 МЯСОРУБКА #{battle.number}"
    )
    tail = f": {battle.theme}" if battle.theme else ""
    header = f"{base}{tail}\n\n"

    sponsr = ""
    if sponsor_block:
        sponsr = f"{sponsor_block}\n\n"

    projs_info = f"" if parse_html else f""
    for n, proj in enumerate(projects):

        emojis = ("1️⃣", "2️⃣", "3️⃣")
        num_emoji = emojis[n]

        proj_info = (
                    f'{num_emoji} <b><a href="{html.escape(proj.link)}">{html.escape(proj.name)} — {html.escape(proj.subtitle)}</a></b>\n'
                    f"<b>👉 Суть: </b>{html.escape(proj.summ)}\n"
                    f"<b>🔥 Почему круто: </b>{html.escape(proj.uniq)}\n\n"
                    ) if parse_html else (
                    f'{num_emoji} {html.escape(proj.name)} — {html.escape(proj.subtitle)}\n'
                    f"👉 Суть: {html.escape(proj.summ)}\n"
                    f"🔥 Почему круто: {html.escape(proj.uniq)}\n\n"
                    )
        projs_info += f"{proj_info}"

    footer = f'💬 <b>Фидбек, критика и общение — в нашей <a href="https://t.me/rugalniya">Ругальне</a></b>' if parse_html else f"💬 Фидбек, критика и общение — в нашей Ругальне"

    result = f"{header}{sponsr}{projs_info}{footer}"

    return result


async def publish(db_session):
    # сам создает батл. а потом генерирует текст и отправляет в пост на канал. также создает голосование
    # все что щас делает "handlers/general.py - Новый батл"
    # также пишет участникам - правила и все такое. broadcast

    btl_info = await create(db_session)
    
    if not btl_info:
        return None

    channel_bot = create_bot(config.channel_bot_token.get_secret_value())
    public_bot = create_bot(config.public_bot_token.get_secret_value())

    new_battle: Battle = btl_info["battle"]
    projects: list[Project] = btl_info["projects"]

    battle_text: str = await build_battle_post_text(new_battle, projects)

    new_battle.status = BattleStatus.ACTIVE

    now = datetime.now(UTC)
    new_battle.published_at = now
    end_date = next_sunday_date(now, end_time=time(13, 0))
    new_battle.ends_at = end_date

    # публикация текста на канал
    review_post = await channel_bot.send_message(config.channel_tg_id, battle_text, link_preview_options=LinkPreviewOptions(is_disabled=True))

    emojis = ("1️⃣", "2️⃣", "3️⃣")
    
    # создание голосования
    poll_post = await channel_bot.send_poll(
        chat_id=config.channel_tg_id,
        question="Выбирай самый крутой проект 👇",
        options=[
            f"{emojis[n]} {proj.name}" for n, proj in enumerate(projects)
        ],
        is_anonymous=True,                # анонимно
        allows_multiple_answers=False,    # только один вариант
        hide_results_until_closes=True,   # скрыть результаты
        close_date=end_date,              # авто заверешние в указ дату
        members_only=False,               # голлоосвать могут все (не только сабы)
        shuffle_options=False,            # по порядку
        allows_revoting=True,             # можно отенить голос
    )

    new_battle.review_post_id = review_post.message_id
    new_battle.poll_post_id = poll_post.message_id

    await db_session.commit()

    # отписывает участникам
    user_ids = [proj.user_id for proj in projects]
    await run_broadcast(None, 
                  user_ids,
                    "🥩 <b>Твой проект попал на Мясорубку!</b>\n\n"
                    "Поздравляем! Твой проект участвует в батле. Теперь самое время "
                    "рассказать о нём другим и побороться за победу! 🔥\n\n"
                    "📋 <b>Напоминаем правила:</b>\n\n"
                    "🥇 <b>Результаты батла</b>\n"
                    "Итоги голосования подведём в субботу в 16:00 МСК.\n\n"
                    "📢 <b>Привлекай голоса</b>\n"
                    "Можешь делиться ссылкой на голосование где угодно: "
                    "отправлять друзьям, публиковать в своих каналах и чатах, "
                    "просить знакомых поддержать твой проект.\n\n"
                    "🚫 <b>Но есть одно ограничение:</b> накрутка голосов и использование ботов запрещены.\n\n"
                    "🏆 <b>Что получит победитель?</b>\n"
                    "— Отдельный пост с продвижением проекта на канале Мясорубки.\n"
                    "— Навсегда попадёт в Зал славы Мясорубки!\n\n"
                    "⚔️ Удачи в батле! Пусть победит сильнейший проект!", 
                    public_bot)

    await channel_bot.session.close()
    await public_bot.session.close()


async def finish():
    pass


async def result_text_gen(battle: Battle, win_project: Project, parse_html=True) -> str:
    pass


async def public_result():
    # завершает батл. публикует результат.
    # поздравляет победителя в ЛС
    # остальным говорит не отчаиваться и ебашить дальше
    pass


if __name__ == "__main__":
    asyncio.run(main())
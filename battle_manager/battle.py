import project_selector

from shared.db.conn import async_session_maker

from shared.db.models.user import User, UserStatus
from shared.db.models.project import Project, ProjectStatus
from shared.db.models.battle import Battle, BattleStatus

from shared.db.requests.battle import create_battle, get_latest_finished_battle, get_latest_active_battle, add_battle_winner

from shared.services.broadcast import run_broadcast

from shared.utils.datetime import next_saturday_date
from shared.utils.bot import create_bot

from shared.config import config

from sqlalchemy.ext.asyncio import AsyncSession

from aiogram.types import LinkPreviewOptions, Poll, Message

from aiogram.exceptions import TelegramForbiddenError

from datetime import datetime, time, UTC

import asyncio
import logging
import html


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s:%(lineno)d | %(message)s",
)


logger = logging.getLogger(__name__)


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

    latest_battle: Battle = await get_latest_finished_battle(db_session)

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
    end_date = next_saturday_date(now, end_time=time(13, 0))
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


async def finish(db_session: AsyncSession, battle_id: int = None) -> dict:
    # завершает самый последний активный батл, если не передан явно в аргументах
    # возвращает победителя, и остальные проекты

    logger.info("get latest active battle")
    latest_battle: Battle = await get_latest_active_battle(db_session)

    if not latest_battle:
        logger.info("latest battle = None")
        return
    
    # получает результаты опроса
    logger.info("get poll results")
    channel_bot = create_bot(config.channel_bot_token.get_secret_value())
    poll_post: Message = await channel_bot.forward_message(chat_id=config.service_channel_tg_id, 
                                                           from_chat_id=config.channel_tg_id, 
                                                           message_id=latest_battle.poll_post_id)
    poll_info: Poll = poll_post.poll

    if not poll_info or not poll_info.is_closed:
        logger.info("poll is not closed. result is not found")
        await channel_bot.session.close()
        return

    # получаем проекты батла
    # проекты уже отсортированы по позиции
    logger.info("get battle projects")
    projects: list[Project] = [link.project for link in latest_battle.project_links]

    results = [
        (proj, poll_info.options[i].voter_count)
        for i, proj in enumerate(projects)
    ]

    results.sort(key=lambda item: item[1], reverse=True)

    if not results:
        logger.info("no poll results")
        await channel_bot.session.close()
        return

    winner_project, winner_votes = results[0]

    # проверяем ничью
    # Все участники, набравшие максимум голосов (при длине > 1 это и есть ничья)
    top_results = [item for item in results if item[1] == winner_votes]
    is_tie = len(top_results) > 1

    await channel_bot.delete_message(
        chat_id=config.service_channel_tg_id,
        message_id=poll_post.message_id,
    )

    await channel_bot.session.close()

    # меняем статусы проектов
    for proj in projects:
        proj.status = ProjectStatus.POST_BATTLE

    # меняет статус батла на финиш
    latest_battle.status = BattleStatus.FINISHED

    tied_projects = []

    if is_tie:
        # ничья
        tied_projects = [proj for proj, _ in top_results]
        logger.info("tie for first place between %s with %d votes", tied_projects, winner_votes)
    else:
        # записывает победителя в Battle Winners
        await add_battle_winner(db_session, latest_battle.id, winner_project.id)

    await db_session.commit()

    return {
            "battle": latest_battle, 
            "winner": winner_project, 
            "other": [proj for proj in projects if proj != winner_project], 
            "is_tie": is_tie, 
            "tied_projects": tied_projects
            }


async def build_result_post_text(battle: Battle, project: Project, is_tie: bool, parse_html=True) -> str:

    if is_tie:

        header = f"🥊 <b>Батл #{battle.number} завершён — ничья!</b>"
        return header

    else:

        header = f"<b>🏆 Победитель МЯСОРУБКИ #{battle.number}</b>\n\n"

        project_info = f'<b><a href="{html.escape(project.link, quote=True)}">{html.escape(project.name)}</a></b> — {html.escape(project.subtitle)}\n\n'

        author_info = (
            "ℹ️ <i>Информация об авторе недоступна, "
            "поскольку его профиль не прошёл модерацию.</i>\n\n"
        )
        
        if project.user.status == UserStatus.READY:
            author_info = (
                f"<b>🥇 Автор:</b> {html.escape(project.user.name)}\n"
                f"<b>💬 О себе:</b> {html.escape(project.user.about)}\n"
                f'<b><a href="{html.escape(project.user.portfolio, quote=True)}">🔗 Найти меня можно здесь</a></b>\n\n'
            )

        footer = f'<b>Давайте поддержим автора и его проект! ⭐️</b>\n\n<b>🏛 Проект попадает в <a href="https://t.me/submeat_bot">Зал славы</a></b>'

        return header + project_info + author_info + footer


async def public_result(db_session):
    # завершает батл
    
    battle_result = await finish(db_session)

    if not battle_result:
        print("if not battle_result")
        return

    battle: Battle = battle_result['battle']
    winner: Project = battle_result['winner']
    other: list[Project] = battle_result['other']
    is_tie: bool = battle_result['is_tie']
    tied_projects: list[Project] = battle_result['tied_projects']

    channel_bot = create_bot(config.channel_bot_token.get_secret_value())
    public_bot = create_bot(config.public_bot_token.get_secret_value())

    # публикует результат
    result_text = await build_result_post_text(battle, winner, is_tie)
    await channel_bot.send_message(config.channel_tg_id, result_text, link_preview_options=LinkPreviewOptions(is_disabled=True))

    if not is_tie:

        # поздравляет победителя в ЛС
        try:
            await public_bot.send_message(winner.user_id, "🏆 <b>Поздравляем с победой в Мясорубке!</b>\n\nТвой проект занял первое место в батле! 🔥")
        except TelegramForbiddenError:
            pass

        # остальным говорит не отчаиваться и ебашить дальше
        await run_broadcast(None, 
                            [proj.user_id for proj in other],
                            "🥊 <b>Батл завершён!</b>\n\n"
                            "На этот раз твой проект не занял первое место, "
                            "но это не повод останавливаться!\n\n"
                            "Спасибо, что принял участие в Мясорубке и представил свой проект нашей аудитории. ❤️\n\n"
                            "🚀 Продолжай развивать проект, рассказывай о нём и следи за новыми возможностями продвижения.\n\n"
                            "Впереди ещё много батлов. Возможно, в следующий раз победа будет за тобой! 🥩", 
                            public_bot)

    else:
        all_projects = other + [winner]
        await run_broadcast(None, 
                            [proj.user_id for proj in all_projects],
                            "🤝 <b>Батл завершён — ничья!</b>\n\n"
                            "Проекты набрали одинаковое количество голосов — "
                            "поэтому в этом раунде я не выбрал победителя.\n\n"
                            "Спасибо, что принял участие в Мясорубке и представил свой проект нашей аудитории. ❤️\n\n"
                            "🚀 Можешь смело закинуть проект в бота ещё раз — он снова встанет в очередь "
                            "и однажды попадёт в новый батл, где у тебя будет шанс забрать чистую победу! 🥩",
                            public_bot)

    await channel_bot.session.close()
    await public_bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
import texts.notifications as txt

import asyncio
import json
import html

from aiogram import Bot

from shared.keyboards import get_retry_registration_keyboard, get_fix_project_button, get_my_projects_button
from shared.utils.redis import get_redis_client

import redis.exceptions as rexc

from shared.keyboards import get_ok_keyboard
from texts import common


async def start_notification_worker(bot: Bot):
    
    redis_client = get_redis_client()

    while True:
        try:
            result = await redis_client.brpop("admin_public_moder_queue", timeout=10)
            if result:
                _, raw_data = result
                data = json.loads(raw_data.decode("utf-8"))

                _type = data["_type"]

                if _type == "exchange":
                    await exchange_notification(bot, data)
                    continue

                if _type == "registration":
                
                    user_id = data["user_id"]
                    decision = data["decision"]
                    reason = data["reason"]

                    # Шлем сообщение пользователю
                    if decision == "approved":
                        await bot.send_message(
                            user_id,
                            txt.PROFILE_APPROVED,
                            parse_mode="HTML"
                        )
                    else:
                        await bot.send_message(
                            user_id,
                            txt.PROFILE_REJECTED.format(reason=html.escape(str(reason))),
                            parse_mode="HTML",
                            reply_markup=get_retry_registration_keyboard()
                        )

                if _type == "project_submit":

                    user_id = data["user_id"]
                    decision = data["decision"]
                    reason = data["reason"]
                    project_name = data["project_name"]
                    project_link = data["project_link"]
                    project_id = data["project_id"]
                    

                    project_info = txt.PROJECT_LINK.format(project_link=html.escape(project_link), project_name=html.escape(project_name))

                    edited = data.get("post_battle_edit")
                    if decision == "approved":
                        await bot.send_message(
                            user_id,
                            (txt.EDIT_APPROVED if edited else txt.PROJECT_APPROVED).format(project_info=project_info),
                            parse_mode="HTML",
                            reply_markup=get_my_projects_button(),
                            disable_web_page_preview=True
                        )
                        
                    else:
                        await bot.send_message(
                            user_id,
                            (txt.EDIT_REJECTED if edited else txt.PROJECT_REJECTED).format(project_info=project_info, reason=html.escape(reason)),
                            parse_mode="HTML",
                            reply_markup=get_fix_project_button(project_id=project_id),
                            disable_web_page_preview=True
                        )

        except rexc.TimeoutError:
            pass
                    
        except Exception as e:
            print(f"Ошибка в воркере уведомлений: {e}")
            await asyncio.sleep(3)


async def exchange_notification(bot, data):
    from texts import ideas as t
    from keyboards.ideas import btn, kb


    event = data["event"]
    title = html.escape(data["title"])
    markup = None
    if event == "catalog_solution":
        body = t.NEW_SOLUTION.format(title=title, project=html.escape(data["name"]))
        markup = kb([btn(t.VIEW_SOLUTION, f"project:mine:{data['idea']}:{data['project_id']}")])
    elif event == "project":
        body = t.PUBLISHED.format(title, html.escape(data["name"]))
        project_id = data.get("project_id")
        if project_id is None:
            # В событиях, отправленных до обновления админки, есть только ссылка.
            from shared.db.conn import async_session_maker
            from shared.db.requests.ideas import projects

            async with async_session_maker() as session:
                linked = await projects(session, data["idea"])
                project_id = next((item.id for item in linked
                                   if item.link == data["link"] and item.name == data["name"]), None)

        if project_id is not None:
            markup = kb([btn(t.VIEW, f"project:mine:{data['idea']}:{project_id}")])
        else:
            markup = kb([btn(t.BACK, f"same:mine:{data['idea']}")])

    # Уведомление об одобрении дополнения.
    elif event == "open" and data["kind"] == "note" and data.get("body"):
        body = t.NOTE_APPROVED.format(
            idea_id=data["idea_id"],
            note=t.note_quote(data["body"]),
        )
        markup = get_ok_keyboard(common.BTN_OK)

    # Уведомление об одобрении решения.
    elif event == "open" and data["kind"] == "link" and data.get("body"):
        from handlers.ideas import format_solution

        body = t.SOLUTION_APPROVED.format(
            idea_id=data["idea_id"],
            solution=t.solution_quote(format_solution(data["body"])),
        )
        markup = get_ok_keyboard(common.BTN_OK)

    # Уведомление об отклонении идеи.
    elif event == "fail" and data["kind"] == "idea":
        body = t.declined(
            data.get("idea_id"),
            data["title"],
            data["reason"],
        )

        markup = kb([
            btn(t.RETRY, "new")
        ])

    # Уведомление об отклонении дополнения.
    elif event == "fail" and data["kind"] == "note" and data.get("body"):
        body = t.NOTE_REJECTED.format(
            idea_id=data["idea_id"],
            note=t.note_quote(data["body"]),
            reason=html.escape(data["reason"]),
        )

        markup = kb([
            btn(t.RETRY, f"addnote:all:{data['idea_id']}")
        ])

    # Уведомление об отклонении решения.
    elif event == "fail" and data["kind"] == "link" and data.get("body"):
        from handlers.ideas import format_solution

        body = t.SOLUTION_REJECTED.format(
            idea_id=data["idea_id"],
            solution=t.solution_quote(format_solution(data["body"])),
            reason=html.escape(data["reason"]),
        )

        markup = kb([
            btn(t.RETRY, f"addlink:all:{data['idea_id']}")
        ])

    # Уведомление автору идеи о новом решении.
    elif event == "updated" and data["kind"] == "link":
        from valids import validate_project_url

        fields = data.get("body", "").split("\n", 2)
        project = "новый проект"

        if len(fields) >= 2:
            name, link = fields[:2]

            if not validate_project_url(link, max_len=1000):
                project = (
                    f'<a href="{html.escape(link)}">'
                    f'{html.escape(name)}</a>'
                )

        body = t.NEW_SOLUTION.format(
            project=project,
            title=title,
        )

        idea_id = data["idea_id"]
        post_id = data.get("post_id")

        if post_id is not None:
            markup = kb([
                btn(
                    t.VIEW_SOLUTION,
                    f"solution:mine:{idea_id}:{post_id}"
                )
            ])
        else:
            markup = kb([
                btn(t.BACK, f"same:mine:{idea_id}")
            ])

    # Уведомление о новом разработчике.
    elif event == "taken":
        body = t.TAKEN_NOTICE.format(title)
        markup = get_ok_keyboard(common.BTN_OK)

    # Уведомление автору идеи о новом дополнении.
    elif event == "updated" and data["kind"] == "note":
        body = t.UPDATED.format(
            title,
            html.escape(data["body"])
        )
        markup = get_ok_keyboard(common.BTN_OK)

    # Уведомление об одобрении идеи.
    elif event == "open" and data["kind"] == "idea":
        body = t.IDEA_APPROVED.format(title)
        markup = get_ok_keyboard(common.BTN_OK)

    else:
        body = f"{t.KINDS[data['kind']]} · {title}\n"
        body += (
            t.APPROVED
            if event == "open"
            else t.REJECTED + "\n" + html.escape(data["reason"])
        )
    await bot.send_message(data["user_id"], body, parse_mode="HTML", reply_markup=markup,
                           disable_web_page_preview=True)

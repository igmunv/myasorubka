from aiogram.fsm.state import State, StatesGroup


class RegistrationState(StatesGroup):
    waiting_for_start = State()
    waiting_for_name = State()
    waiting_for_portfolio = State()
    waiting_for_about = State()
    waiting_for_check = State()


class ProjectSubmitState(StatesGroup):
    idea = State()
    waiting_for_intro = State()
    waiting_for_start = State()
    waiting_for_category = State()
    waiting_for_category_confirm = State()
    waiting_for_sub_category = State()
    waiting_for_sub_category_confirm = State()
    waiting_for_name = State()
    waiting_for_link = State()
    waiting_for_subtitle = State()
    waiting_for_summary = State()
    waiting_for_uniq = State()
    waiting_for_check = State()


class RoleSelectState(StatesGroup):
    waiting_for_select = State()


class ChatsFindState(StatesGroup):
    waiting_for_select_category = State()
    waiting_for_self_promo_allowed = State()
    waiting_for_member_count = State()
    waiting_for_activity = State()
    viewing_results = State()


class IdeaState(StatesGroup):
    solution_name = State()
    solution_url = State()
    solution_description = State()
    title = State()
    body = State()
    preview = State()

from aiogram.fsm.state import State, StatesGroup


class RegistrationState(StatesGroup):
    waiting_for_start = State()
    waiting_for_name = State()
    waiting_for_portfolio = State()
    waiting_for_about = State()
    waiting_for_check = State()


class ProjectSubmitState(StatesGroup):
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
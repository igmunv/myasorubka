from aiogram.fsm.state import State, StatesGroup

class RegRejectedState(StatesGroup):
    waiting_for_reason = State()

class ProjSubmitRejectState(StatesGroup):
    waiting_for_reason = State()

class BroadcastState(StatesGroup):
    waiting_for_text = State()
    waiting_for_check = State()
    waiting_for_quest_send_main_keyboard = State()
    waiting_for_test_confirm = State()
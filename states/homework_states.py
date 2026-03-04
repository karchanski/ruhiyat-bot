from aiogram.fsm.state import State, StatesGroup

class CreateHomework(StatesGroup):
    waiting_for_meeting_id = State()
    waiting_for_text = State()
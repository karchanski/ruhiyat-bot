from aiogram.fsm.state import State, StatesGroup

class CreateMeeting(StatesGroup):
    waiting_for_date = State()
    waiting_for_time = State()
    waiting_for_format = State()
    waiting_for_location = State()
    waiting_for_description = State()
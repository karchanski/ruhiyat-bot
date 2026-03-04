from aiogram.fsm.state import State, StatesGroup

class CreateField(StatesGroup):
    waiting_for_name = State()
    waiting_for_type = State()
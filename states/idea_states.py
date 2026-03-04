from aiogram.fsm.state import State, StatesGroup


class CreateIdea(StatesGroup):
    answering = State()
    waiting_change_text = State()

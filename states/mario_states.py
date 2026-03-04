from aiogram.fsm.state import State, StatesGroup


class MarioSettingsState(StatesGroup):
    waiting_for_value = State()

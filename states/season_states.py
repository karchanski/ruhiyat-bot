from aiogram.fsm.state import State, StatesGroup


class SeasonStates(StatesGroup):
    waiting_for_name = State()

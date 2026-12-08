from aiogram.fsm.state import State, StatesGroup

class TrainingStates(StatesGroup):
    choosing_topic = State()
    answering_question = State()

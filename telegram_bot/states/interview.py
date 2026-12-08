from aiogram.fsm.state import State, StatesGroup

class InterviewStates(StatesGroup):
    choosing_topic = State()
    answering_question = State()
    showing_results = State()

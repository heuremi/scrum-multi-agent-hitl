import threading

from agent_flow.application.ports import SurveyRepository
from agent_flow.domain.survey import SurveyAlreadyAnswered


class MemorySurveyRepository(SurveyRepository):
    """Keeps the responses in a dictionary; they are lost when the program closes."""

    def __init__(self):
        self._responses = {}  # by (session_id, moment), in the order they were given
        self._lock = threading.Lock()

    def add(self, response):
        with self._lock:
            key = (response.session_id, response.moment)
            if key in self._responses:
                raise SurveyAlreadyAnswered(response.session_id, response.moment)
            self._responses[key] = response

    def of_session(self, session_id):
        with self._lock:
            return [response for (session, _), response in self._responses.items() if session == session_id]

from functools import lru_cache

from langchain_openai import ChatOpenAI

from agent_flow.config import OPENROUTER_API_KEY, OPENROUTER_BASE_URL


class OpenRouterChatModel:
    def __init__(self, model, temperature=0):
        self.model = model
        self.temperature = temperature
        self._client = None

    def _get_client(self):
        if self._client is None:
            self._client = ChatOpenAI(
                model=self.model,
                base_url=OPENROUTER_BASE_URL,
                api_key=OPENROUTER_API_KEY,
                temperature=self.temperature,
            )
        return self._client

    def ask(self, system, user):
        answer = self._get_client().invoke([("system", system), ("human", user)])
        return answer.content


@lru_cache
def get_chat_model(model, temperature=0):
    return OpenRouterChatModel(model, temperature)

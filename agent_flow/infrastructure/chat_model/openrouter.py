from langchain_openai import ChatOpenAI

from agent_flow.application.ports import ChatModel

BASE_URL = "https://openrouter.ai/api/v1"


class OpenRouterChatModel(ChatModel):
    def __init__(self, model, api_key, temperature=0):
        self.model = model
        self.api_key = api_key
        self.temperature = temperature
        self._client = None

    def _get_client(self):
        if self._client is None:
            self._client = ChatOpenAI(
                model=self.model,
                base_url=BASE_URL,
                api_key=self.api_key,
                temperature=self.temperature,
            )
        return self._client

    def ask(self, system, user):
        answer = self._get_client().invoke([("system", system), ("human", user)])
        return answer.content

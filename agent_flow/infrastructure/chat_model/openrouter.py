from langchain_openai import ChatOpenAI

from agent_flow.application.ports import ChatModel

BASE_URL = "https://openrouter.ai/api/v1"


def build_openrouter_model(model, api_key, temperature=0):
    """A LangChain chat model that talks to OpenRouter.

    The PO agent passes it to create_agent, because the agent needs tool calling.
    OpenRouterChatModel wraps it behind the ChatModel port (text in, text out) for the classifier.
    """
    return ChatOpenAI(model=model, base_url=BASE_URL, api_key=api_key, temperature=temperature)


class OpenRouterChatModel(ChatModel):
    def __init__(self, model, api_key, temperature=0):
        self.model = model
        self.api_key = api_key
        self.temperature = temperature
        self._client = None

    def _get_client(self):
        """Build the model on first use, so a missing API key only fails when the model is called."""
        if self._client is None:
            self._client = build_openrouter_model(self.model, self.api_key, self.temperature)
        return self._client

    def ask(self, system, user):
        answer = self._get_client().invoke([("system", system), ("human", user)])
        return answer.content

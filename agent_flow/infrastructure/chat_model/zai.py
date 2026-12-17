from langchain_openai import ChatOpenAI

from agent_flow.application.ports import ChatModel

BASE_URL = "https://api.z.ai/api/paas/v4"


def build_zai_model(model, api_key, temperature=0, reasoning_effort=None):
    """A LangChain chat model that talks to Z.AI.

    The PO agent passes it to create_agent, because the agent needs tool calling.
    ZaiChatModel wraps it behind the ChatModel port (text in, text out) for the classifier.
    reasoning_effort is the reasoning level (low, high or max); None sends none and Z.AI uses its default.
    """
    return ChatOpenAI(
        model=model, base_url=BASE_URL, api_key=api_key, temperature=temperature, reasoning_effort=reasoning_effort
    )


class ZaiChatModel(ChatModel):
    def __init__(self, model, api_key, temperature=0, reasoning_effort=None):
        self.model = model
        self.api_key = api_key
        self.temperature = temperature
        self.reasoning_effort = reasoning_effort
        self._client = None

    def _get_client(self):
        """Build the model on first use, so a missing API key only fails when the model is called."""
        if self._client is None:
            self._client = build_zai_model(self.model, self.api_key, self.temperature, self.reasoning_effort)
        return self._client

    def ask(self, system, user):
        answer = self._get_client().invoke([("system", system), ("human", user)])
        return answer.content

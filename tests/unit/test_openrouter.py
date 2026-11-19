from agent_flow.infrastructure.chat_model.openrouter import BASE_URL, OpenRouterChatModel, build_openrouter_model


def test_the_model_talks_to_openrouter():
    model = build_openrouter_model("some/model", api_key="key")

    assert model.model_name == "some/model"
    assert model.openai_api_base == BASE_URL
    assert model.temperature == 0


def test_the_port_builds_the_same_model():
    client = OpenRouterChatModel("some/model", api_key="key", temperature=0.5)._get_client()

    assert client.model_name == "some/model"
    assert client.openai_api_base == BASE_URL
    assert client.temperature == 0.5

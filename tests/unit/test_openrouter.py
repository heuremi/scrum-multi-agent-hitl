from agent_flow.infrastructure.chat_model.openrouter import BASE_URL, build_openrouter_model


def test_the_model_talks_to_openrouter():
    model = build_openrouter_model("some/model", api_key="key")

    assert model.model_name == "some/model"
    assert model.openai_api_base == BASE_URL
    assert model.temperature == 0


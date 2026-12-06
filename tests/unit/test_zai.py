from agent_flow.infrastructure.chat_model.zai import BASE_URL, build_zai_model


def test_the_model_talks_to_zai():
    model = build_zai_model("some-model", api_key="key")

    assert model.model_name == "some-model"
    assert model.openai_api_base == BASE_URL
    assert model.temperature == 0

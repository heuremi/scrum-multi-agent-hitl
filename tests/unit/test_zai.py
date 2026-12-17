from agent_flow.infrastructure.chat_model.zai import BASE_URL, ZaiChatModel, build_zai_model


def sent(model):
    """What the model sends to Z.AI for one message, without the messages."""
    payload = model._get_request_payload([("human", "hi")])
    del payload["messages"]
    return payload


def test_the_model_talks_to_zai():
    model = build_zai_model("some-model", api_key="key")

    assert model.model_name == "some-model"
    assert model.openai_api_base == BASE_URL
    assert model.temperature == 0


def test_the_model_asks_for_the_given_reasoning_level():
    model = build_zai_model("some-model", api_key="key", reasoning_effort="high")

    assert sent(model)["reasoning_effort"] == "high"
    assert sent(model)["temperature"] == 0


def test_without_a_level_the_model_sends_none():
    model = build_zai_model("some-model", api_key="key")

    assert "reasoning_effort" not in sent(model)


def test_the_classifier_model_passes_its_level_on():
    classifier = ZaiChatModel("some-model", api_key="key", reasoning_effort="high")

    assert sent(classifier._get_client())["reasoning_effort"] == "high"

import pytest

import main
from agent_flow.config import REASONING_EFFORT
from agent_flow.infrastructure.connections import CHECK_TIMEOUT


def test_a_broken_questionnaire_file_stops_with_a_message(tmp_path):
    path = tmp_path / "q.json"
    path.write_text("{", encoding="utf-8")

    with pytest.raises(SystemExit) as stop:
        main.open_questionnaires(path)

    assert str(path) in str(stop.value)
    assert "not valid" in str(stop.value)


def test_the_repository_questionnaire_file_opens():
    assert main.open_questionnaires() is not None


def test_the_check_of_the_jira_connection_does_not_wait_longer_than_the_others():
    jira = main.build_connections().connections[0].jira

    assert jira.timeout == CHECK_TIMEOUT


def test_the_classifier_asks_glm_for_the_configured_level():
    assert main.build_classifier().reasoning_effort == REASONING_EFFORT


def test_the_product_owner_asks_glm_for_the_configured_level(monkeypatch):
    levels = []
    real = main.build_zai_model

    def recording(*args, **kwargs):
        levels.append(kwargs.get("reasoning_effort"))
        return real(*args, **kwargs)

    monkeypatch.setattr(main, "build_zai_model", recording)

    main.build_product_owner()

    assert levels == [REASONING_EFFORT]


def test_the_developer_asks_opencode_for_the_configured_level():
    assert main.build_developer().runner.model == "zai/glm-5.3-flash#high"

import pytest

import main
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

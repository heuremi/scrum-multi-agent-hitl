from agent_flow.infrastructure.platform.machine_id import machine_id


def test_the_id_is_created_once_and_then_reused(tmp_path):
    path = tmp_path / ".agent_flow" / "machine_id"

    first = machine_id(path)

    assert path.read_text(encoding="utf-8") == first
    assert machine_id(path) == first


def test_an_empty_file_gets_a_new_id(tmp_path):
    path = tmp_path / "machine_id"
    path.write_text("", encoding="utf-8")

    assert machine_id(path) != ""

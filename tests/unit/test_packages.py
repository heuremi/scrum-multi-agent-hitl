from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[2] / "agent_flow"


def test_every_code_folder_is_a_package():
    """import-linter skips folders without __init__.py, so their imports would go unchecked."""
    missing = [
        str(folder.relative_to(PACKAGE.parent))
        for folder in PACKAGE.rglob("*")
        if folder.is_dir() and any(folder.glob("*.py")) and not (folder / "__init__.py").exists()
    ]
    assert missing == []

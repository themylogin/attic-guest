import pytest

from attic_guest.settings import load_settings


def test_missing_variable_names_it(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ATTIC_KEY")

    with pytest.raises(KeyError, match="'ATTIC_KEY'"):
        load_settings()


def test_reads_environment() -> None:
    settings = load_settings()

    assert settings.attic_url == "http://fakes:8000"
    assert settings.attic_key == "e2e-key"

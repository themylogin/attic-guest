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


def test_missing_trusted_proxy_trusts_no_proxy(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TRUSTED_PROXY")

    assert load_settings().trusted_proxy is None


def test_trusted_proxy_accepts_a_network(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRUSTED_PROXY", "172.18.0.0/16")

    settings = load_settings()

    assert str(settings.trusted_proxy) == "172.18.0.0/16"

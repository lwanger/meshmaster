"""The Anthropic API key lives in the operating system's keychain (never in the settings file)."""
import pytest

from meshmaster import keystore


class FakeKeyring:
    def __init__(self):
        self.items = {}

    def get_password(self, service, user):
        return self.items.get((service, user))

    def set_password(self, service, user, password):
        self.items[(service, user)] = password

    def delete_password(self, service, user):
        self.items.pop((service, user), None)


@pytest.fixture
def ring(monkeypatch):
    fake = FakeKeyring()
    monkeypatch.setattr(keystore, "_keyring", lambda: fake)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    return fake


def test_a_stored_key_comes_back(ring):
    assert keystore.get_api_key() == ""
    assert keystore.store_api_key("sk-ant-123") is True
    assert keystore.get_api_key() == "sk-ant-123"
    assert keystore.keychain_available()


def test_storing_an_empty_key_removes_it(ring):
    keystore.store_api_key("sk-ant-123")
    keystore.store_api_key("")
    assert keystore.get_api_key() == ""


def test_the_environment_variable_is_used_when_the_keychain_has_nothing(ring, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-from-env")
    assert keystore.get_api_key() == "sk-from-env"
    keystore.store_api_key("sk-in-keychain")
    assert keystore.get_api_key() == "sk-in-keychain"


def test_without_a_keychain_nothing_is_stored_and_the_variable_still_works(monkeypatch):
    monkeypatch.setattr(keystore, "_keyring", lambda: None)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-from-env")
    assert not keystore.keychain_available()
    assert keystore.store_api_key("sk-ant-123") is False
    assert keystore.get_api_key() == "sk-from-env"


def test_a_broken_keychain_is_treated_as_absent(monkeypatch):
    class Broken:
        def get_password(self, *a):
            raise RuntimeError("locked")

        set_password = delete_password = get_password

    monkeypatch.setattr(keystore, "_keyring", lambda: Broken())
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert keystore.get_api_key() == ""
    assert keystore.store_api_key("x") is False

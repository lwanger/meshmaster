"""Where the Anthropic API key is kept: the operating system's keychain (through the optional `keyring` package),
never the settings file. The ANTHROPIC_API_KEY environment variable is used when the keychain holds nothing."""
import importlib
import os

SERVICE = "meshmaster"
USER = "anthropic-api-key"


def _keyring():
    """The keyring module, or None when it is not installed."""
    try:
        return importlib.import_module("keyring")
    except ImportError:
        return None


def keychain_available():
    return _keyring() is not None


def get_api_key():
    """The key from the keychain, else the ANTHROPIC_API_KEY variable, else an empty string."""
    ring = _keyring()
    if ring is not None:
        try:
            key = ring.get_password(SERVICE, USER)
            if key:
                return key
        except Exception:  # a locked or broken keychain counts as empty
            pass
    return os.environ.get("ANTHROPIC_API_KEY", "")


def store_api_key(key):
    """Keep the key in the keychain (an empty key removes it). False when there is no usable keychain."""
    ring = _keyring()
    if ring is None:
        return False
    try:
        if key:
            ring.set_password(SERVICE, USER, key)
        else:
            ring.delete_password(SERVICE, USER)
    except Exception:
        return False
    return True

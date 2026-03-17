"""Tests for ssh_creds.load_ssh_creds() — SRCS-02."""
import json
import pytest


def test_load_from_env_vars(monkeypatch, tmp_path):
    """load_ssh_creds reads from SSH_<id>_HOST env vars with correct field mapping."""
    from app.indexer.ssh_creds import load_ssh_creds

    monkeypatch.setenv("SSH_5_HOST", "192.168.1.99")
    monkeypatch.setenv("SSH_5_PORT", "2222")
    monkeypatch.setenv("SSH_5_USER", "alice")
    monkeypatch.setenv("SSH_5_KEY_PATH", "/home/alice/.ssh/id_rsa")
    monkeypatch.setenv("SSH_5_PASSWORD", "")

    creds = load_ssh_creds(5)

    assert creds["host"] == "192.168.1.99"
    assert creds["port"] == 2222
    assert creds["username"] == "alice"
    assert creds["key_path"] == "/home/alice/.ssh/id_rsa"


def test_load_from_env_vars_default_port(monkeypatch):
    """load_ssh_creds defaults PORT to 22 when SSH_<id>_PORT not set."""
    from app.indexer.ssh_creds import load_ssh_creds

    monkeypatch.setenv("SSH_7_HOST", "10.0.0.1")
    monkeypatch.setenv("SSH_7_USER", "bob")
    monkeypatch.delenv("SSH_7_PORT", raising=False)
    monkeypatch.delenv("SSH_7_KEY_PATH", raising=False)
    monkeypatch.delenv("SSH_7_PASSWORD", raising=False)

    creds = load_ssh_creds(7)

    assert creds["port"] == 22
    assert creds["host"] == "10.0.0.1"


def test_env_vars_take_priority_over_json(monkeypatch, tmp_path):
    """Env vars take priority over JSON file when both are present."""
    from app.indexer import ssh_creds as ssh_creds_mod
    from app.indexer.ssh_creds import load_ssh_creds

    json_file = tmp_path / "ssh_credentials.json"
    json_file.write_text(json.dumps({
        "3": {"host": "json-host", "port": 22, "username": "json-user", "key_path": None, "password": None}
    }))

    monkeypatch.setenv("SSH_3_HOST", "env-host")
    monkeypatch.setenv("SSH_3_USER", "env-user")
    monkeypatch.delenv("SSH_3_PORT", raising=False)
    monkeypatch.delenv("SSH_3_KEY_PATH", raising=False)
    monkeypatch.delenv("SSH_3_PASSWORD", raising=False)
    monkeypatch.setattr(ssh_creds_mod, "_CREDS_FILE", json_file)

    creds = load_ssh_creds(3)

    assert creds["host"] == "env-host"
    assert creds["username"] == "env-user"


def test_load_from_json_file(monkeypatch, tmp_path):
    """load_ssh_creds reads from JSON file when no env vars set."""
    from app.indexer import ssh_creds as ssh_creds_mod
    from app.indexer.ssh_creds import load_ssh_creds

    json_file = tmp_path / "ssh_credentials.json"
    json_file.write_text(json.dumps({
        "2": {"host": "filehost", "port": 2222, "username": "carol", "key_path": "/path/key", "password": None}
    }))

    monkeypatch.delenv("SSH_2_HOST", raising=False)
    monkeypatch.delenv("SSH_2_USER", raising=False)
    monkeypatch.setattr(ssh_creds_mod, "_CREDS_FILE", json_file)

    creds = load_ssh_creds(2)

    assert creds["host"] == "filehost"
    assert creds["port"] == 2222
    assert creds["username"] == "carol"
    assert creds["key_path"] == "/path/key"
    assert creds["password"] is None


def test_missing_creds_raises_key_error(monkeypatch, tmp_path):
    """load_ssh_creds raises KeyError when neither env vars nor JSON entry found."""
    from app.indexer import ssh_creds as ssh_creds_mod
    from app.indexer.ssh_creds import load_ssh_creds

    # Point at a non-existent file
    monkeypatch.setattr(ssh_creds_mod, "_CREDS_FILE", tmp_path / "nonexistent.json")

    # Remove any env vars for source_id=99
    for key in ["SSH_99_HOST", "SSH_99_PORT", "SSH_99_USER", "SSH_99_KEY_PATH", "SSH_99_PASSWORD"]:
        monkeypatch.delenv(key, raising=False)

    with pytest.raises(KeyError):
        load_ssh_creds(99)


def test_json_missing_source_id_raises_key_error(monkeypatch, tmp_path):
    """load_ssh_creds raises KeyError when JSON file exists but source_id not in it."""
    from app.indexer import ssh_creds as ssh_creds_mod
    from app.indexer.ssh_creds import load_ssh_creds

    json_file = tmp_path / "ssh_credentials.json"
    json_file.write_text(json.dumps({"1": {"host": "h", "port": 22, "username": "u", "key_path": None, "password": None}}))

    monkeypatch.setattr(ssh_creds_mod, "_CREDS_FILE", json_file)
    monkeypatch.delenv("SSH_42_HOST", raising=False)

    with pytest.raises(KeyError):
        load_ssh_creds(42)

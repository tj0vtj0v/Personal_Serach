"""SSH credential loader for SSHSourceConnector.

Priority:  env vars (SSH_<source_id>_HOST etc.) > data/ssh_credentials.json > KeyError
"""
import json
import os
from pathlib import Path

_CREDS_FILE = Path("data/ssh_credentials.json")


def load_ssh_creds(source_id: int) -> dict:
    """Return credential dict for the given source_id.

    Looks up env vars first (SSH_<source_id>_HOST), then falls back to
    ``data/ssh_credentials.json``.  Raises ``KeyError`` if neither source is found.

    Returns
    -------
    dict with keys: host (str), port (int), username (str),
                    key_path (str | None), password (str | None)
    """
    prefix = f"SSH_{source_id}_"
    host_var = f"{prefix}HOST"

    if os.environ.get(host_var):
        port_raw = os.environ.get(f"{prefix}PORT", "22")
        key_path = os.environ.get(f"{prefix}KEY_PATH") or None
        password = os.environ.get(f"{prefix}PASSWORD") or None
        return {
            "host": os.environ[host_var],
            "port": int(port_raw),
            "username": os.environ.get(f"{prefix}USER", ""),
            "key_path": key_path,
            "password": password,
        }

    # Fall back to JSON file
    if _CREDS_FILE.exists():
        with _CREDS_FILE.open() as fh:
            data = json.load(fh)
        key = str(source_id)
        if key in data:
            entry = data[key]
            return {
                "host": entry["host"],
                "port": int(entry.get("port", 22)),
                "username": entry["username"],
                "key_path": entry.get("key_path"),
                "password": entry.get("password"),
            }

    raise KeyError(f"No SSH credentials found for source_id={source_id}")

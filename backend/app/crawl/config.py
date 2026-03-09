import json
import os
import logging
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

DEFAULT_EXCLUSIONS: list[str] = [
    ".git", "__pycache__", "node_modules", ".venv", "venv",
    ".idea", ".vscode", "*.egg-info", "dist", "build",
    ".mypy_cache", ".pytest_cache", ".tox",
    "Thumbs.db", ".DS_Store",
]


@dataclass
class CrawlConfig:
    paths: list[str]
    exclusions: list[str] = field(default_factory=lambda: list(DEFAULT_EXCLUSIONS))


def load_crawl_config(config_path: str | None = None) -> CrawlConfig:
    """Load crawl configuration from a JSON file.

    Args:
        config_path: Path to the config JSON file. If not provided, reads
                     CRAWL_CONFIG_PATH env var; if that is also unset, defaults
                     to ``./data/crawl_config.json``.

    Returns:
        CrawlConfig populated from the file.

    Raises:
        FileNotFoundError: If config_path is explicitly provided (either via
                           argument or CRAWL_CONFIG_PATH env var) but does not
                           exist.  When using the built-in default path and the
                           file is absent, a no-op CrawlConfig is returned
                           instead.
    """
    env_override = False

    if config_path is None:
        env_val = os.getenv("CRAWL_CONFIG_PATH", "")
        if env_val:
            config_path = env_val
            env_override = True
        else:
            config_path = "./data/crawl_config.json"
    else:
        # Caller supplied an explicit path — treat as override
        env_override = True

    try:
        with open(config_path) as f:
            data = json.load(f)
    except FileNotFoundError:
        if env_override:
            raise  # User explicitly set a path that doesn't exist
        logger.warning(
            "crawl_config.json not found at %s — crawl will be a no-op. "
            "Create data/crawl_config.json to configure paths.",
            config_path,
        )
        return CrawlConfig(paths=[], exclusions=list(DEFAULT_EXCLUSIONS))

    return CrawlConfig(
        paths=data["paths"],
        exclusions=data.get("exclusions", list(DEFAULT_EXCLUSIONS)),
    )

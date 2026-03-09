"""
RED-phase tests for CrawlConfig load/validate (CRAWL-01).
Imports are placed inside function bodies so pytest can collect the file
even before app/crawl/config.py exists (ImportError deferred to test runtime).
"""
import json
import pytest


def test_load_from_json(tmp_path):
    """Given a JSON file with paths and exclusions, load_crawl_config returns
    a CrawlConfig with those values."""
    from app.crawl.config import CrawlConfig, load_crawl_config  # ImportError until plan 02

    config_file = tmp_path / "crawl_config.json"
    config_file.write_text(json.dumps({"paths": ["/foo"], "exclusions": [".git"]}))

    config = load_crawl_config(str(config_file))

    assert isinstance(config, CrawlConfig)
    assert config.paths == ["/foo"]
    assert config.exclusions == [".git"]


def test_missing_file_default_path_returns_empty(monkeypatch, tmp_path):
    """If config file is missing and no CRAWL_CONFIG_PATH env var is set,
    returns CrawlConfig with paths=[] — no crash."""
    from app.crawl.config import load_crawl_config  # ImportError until plan 02

    # Point CRAWL_CONFIG_PATH to a non-existent file using the default path logic
    monkeypatch.delenv("CRAWL_CONFIG_PATH", raising=False)
    monkeypatch.chdir(tmp_path)  # ensure default ./data/crawl_config.json does not exist

    config = load_crawl_config()

    assert config.paths == []


def test_default_exclusions_applied(tmp_path):
    """If JSON has no 'exclusions' key, DEFAULT_EXCLUSIONS is used."""
    from app.crawl.config import CrawlConfig, load_crawl_config, DEFAULT_EXCLUSIONS  # ImportError until plan 02

    config_file = tmp_path / "crawl_config.json"
    config_file.write_text(json.dumps({"paths": ["/bar"]}))

    config = load_crawl_config(str(config_file))

    assert config.exclusions == DEFAULT_EXCLUSIONS

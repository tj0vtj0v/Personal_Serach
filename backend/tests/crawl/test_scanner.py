"""
RED-phase tests for FileScanner traversal and exclusions (CRAWL-01, CRAWL-02).
Imports are placed inside function bodies so pytest can collect the file
even before app/crawl/scanner.py exists (ImportError deferred to test runtime).
"""
import pytest
from pathlib import Path


def test_single_root_discovers_all_files(file_tree):
    """FileScanner on a single root returns all non-excluded files."""
    from app.crawl.scanner import FileScanner  # ImportError until plan 02

    scanner = FileScanner(exclusions=[".git", "__pycache__", "node_modules", ".venv", "Thumbs.db"])
    found = scanner.scan(file_tree)

    found_names = {p.name for p in found}
    # Included files
    assert "report.pdf" in found_names
    assert "notes.txt" in found_names
    assert "main.py" in found_names
    assert "photo.jpg" in found_names
    # Excluded files must not appear
    assert "config" not in found_names        # inside .git
    assert "cache.pyc" not in found_names     # inside __pycache__
    assert "index.js" not in found_names      # inside node_modules
    assert "pyvenv.cfg" not in found_names    # inside .venv
    assert "Thumbs.db" not in found_names     # excluded by filename pattern


def test_multi_root_discovers_union(tmp_path):
    """FileScanner on two root paths returns the union of all files from both trees."""
    from app.crawl.scanner import FileScanner  # ImportError until plan 02

    root_a = tmp_path / "a"
    root_a.mkdir()
    (root_a / "file_a.txt").write_text("a")

    root_b = tmp_path / "b"
    root_b.mkdir()
    (root_b / "file_b.txt").write_text("b")

    scanner = FileScanner(exclusions=[])
    found = scanner.scan_many([root_a, root_b])

    found_names = {p.name for p in found}
    assert "file_a.txt" in found_names
    assert "file_b.txt" in found_names


def test_exclusions_dir(file_tree):
    """Directories matching exclusion patterns are not traversed
    (.git, node_modules, __pycache__, .venv)."""
    from app.crawl.scanner import FileScanner  # ImportError until plan 02

    scanner = FileScanner(exclusions=[".git", "__pycache__", "node_modules", ".venv"])
    found = scanner.scan(file_tree)

    found_paths = [str(p) for p in found]
    # No path should contain these directory names as components
    for excluded_dir in [".git", "__pycache__", "node_modules", ".venv"]:
        assert not any(
            excluded_dir in Path(p).parts for p in found_paths
        ), f"Found file inside excluded directory: {excluded_dir}"


def test_exclusions_filename(file_tree):
    """Files matching exclusion filename patterns (Thumbs.db) are not returned."""
    from app.crawl.scanner import FileScanner  # ImportError until plan 02

    scanner = FileScanner(exclusions=["Thumbs.db"])
    found = scanner.scan(file_tree)

    found_names = {p.name for p in found}
    assert "Thumbs.db" not in found_names

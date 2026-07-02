import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from generation.answer_generator import AnswerGenerator


def test_extract_used_sources_only_returns_valid_inline_citations():
    generator = AnswerGenerator()
    allowed_sources = [
        "Lohn-Handbuch Stand 13.04.2026.pdf Seite 115",
        "Firmenhandbuch Stand 28.05.2026.pdf Seite 12",
    ]
    answer = (
        "Urlaub ist mit der Kanzleileitung abzustimmen "
        "[Firmenhandbuch Stand 28.05.2026.pdf Seite 12]. "
        "Diese erfundene Quelle wird ignoriert [unknown.pdf Seite 1]."
    )

    assert generator._extract_used_sources(answer, allowed_sources) == [
        "Firmenhandbuch Stand 28.05.2026.pdf Seite 12"
    ]


def test_extract_used_sources_returns_empty_list_without_citations():
    generator = AnswerGenerator()

    assert generator._extract_used_sources(
        "Die bereitgestellten Informationen enthalten dazu keine Angaben.",
        ["Lohn-Handbuch Stand 13.04.2026.pdf Seite 115"],
    ) == []


def test_format_source_uses_filename_and_page_number():
    generator = AnswerGenerator()
    chunk = {
        "file_path": "pareto_docs/Lohn-Handbuch Stand 13.04.2026.pdf",
        "metadata": {"page_number": 23},
    }

    assert generator._format_source(chunk) == "Lohn-Handbuch Stand 13.04.2026.pdf Seite 23"

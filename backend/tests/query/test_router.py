"""Query router stubs — QURY-04, UI-08."""
import pytest


@pytest.mark.skip(reason="Wave 0 stub — implement in plan 13-03 (QURY-04)")
def test_search_stream_yields_sse_token_events():
    """GET /api/search/stream?q=... yields SSE events with event='token'.
    Each event data is a string token from Ollama.
    Stream ends with event='done'."""
    ...


@pytest.mark.skip(reason="Wave 0 stub — implement in plan 13-03 (QURY-04)")
def test_search_stream_yields_two_perspectives():
    """GET /api/search/stream?q=...&perspective=a and perspective=b both work.
    Perspective A focuses on relevance; perspective B on chronological/provenance.
    Each perspective is a separate SSE stream."""
    ...


@pytest.mark.skip(reason="Wave 0 stub — implement in plan 13-03 (UI-08)")
def test_open_folder_calls_subprocess_with_select_flag():
    """POST /api/open-folder {path: str} calls subprocess.run(['explorer.exe', '/select,', path])
    with check=False. Returns 200 {ok: true}."""
    ...

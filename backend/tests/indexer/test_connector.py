"""Tests for LocalSourceConnector — SRCS-01, SRCS-03."""
import pytest


@pytest.mark.skip(reason="Wave 0 stub — implement in 12-02-PLAN.md")
def test_local_discover(db_session, sample_source, file_tree):
    """SRCS-01: discover() returns all eligible files under source.path."""
    pass


@pytest.mark.skip(reason="Wave 0 stub — implement in 12-02-PLAN.md")
def test_hostname_stamped(db_session, sample_source):
    """SRCS-03: Source.hostname is set to socket.gethostname() after first discover() call."""
    pass

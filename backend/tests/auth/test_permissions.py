"""Wave 0 stubs for permission filter tests.

These stubs will be filled with implementations in plan 10-04 (USER-01).
"""
import pytest


@pytest.mark.skip(reason="implemented in 10-04-PLAN")
def test_allowed_source_ids_direct_grant():
    """User with a direct source grant sees that source_id in allowed list (USER-01)."""
    pass


@pytest.mark.skip(reason="implemented in 10-04-PLAN")
def test_allowed_source_ids_via_group():
    """User in a group with source grant sees source_id via group membership (USER-01)."""
    pass


@pytest.mark.skip(reason="implemented in 10-04-PLAN")
def test_empty_grants():
    """User with no grants gets empty list (USER-01)."""
    pass


@pytest.mark.skip(reason="implemented in 10-04-PLAN")
def test_public_source_visible_to_all():
    """Sources with is_public=True appear for any authenticated user (USER-01)."""
    pass

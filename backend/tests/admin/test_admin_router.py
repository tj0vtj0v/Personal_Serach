"""Wave 0 stubs for admin router tests.

These stubs will be filled with implementations in plans 10-03 (FOUND-03, FOUND-04) and 10-05 (FOUND-05).
"""
import pytest


@pytest.mark.skip(reason="implemented in 10-03-PLAN")
def test_create_user():
    """POST /api/admin/users creates a user (FOUND-03)."""
    pass


@pytest.mark.skip(reason="implemented in 10-03-PLAN")
def test_non_admin_forbidden():
    """Non-admin gets 403 on admin endpoints (FOUND-03)."""
    pass


@pytest.mark.skip(reason="implemented in 10-03-PLAN")
def test_deactivate_user():
    """PATCH /api/admin/users/{id} with is_active=false deactivates a user (FOUND-03)."""
    pass


@pytest.mark.skip(reason="implemented in 10-03-PLAN")
def test_list_users():
    """GET /api/admin/users returns list of users (FOUND-03)."""
    pass


@pytest.mark.skip(reason="implemented in 10-03-PLAN")
def test_create_group():
    """POST /api/admin/groups creates a group (FOUND-04)."""
    pass


@pytest.mark.skip(reason="implemented in 10-03-PLAN")
def test_add_user_to_group():
    """POST /api/admin/groups/{id}/members adds a user to a group (FOUND-04)."""
    pass


@pytest.mark.skip(reason="implemented in 10-03-PLAN")
def test_remove_user_from_group():
    """DELETE /api/admin/groups/{id}/members/{user_id} removes a user from a group (FOUND-04)."""
    pass


@pytest.mark.skip(reason="implemented in 10-03-PLAN")
def test_register_source():
    """POST /api/admin/sources registers a source path (FOUND-05)."""
    pass


@pytest.mark.skip(reason="implemented in 10-03-PLAN")
def test_assign_source_to_user():
    """POST /api/admin/sources/{id}/grants with user_id assigns source access to a user (FOUND-05)."""
    pass


@pytest.mark.skip(reason="implemented in 10-03-PLAN")
def test_assign_source_to_group():
    """POST /api/admin/sources/{id}/grants with group_id assigns source access to a group (FOUND-05)."""
    pass

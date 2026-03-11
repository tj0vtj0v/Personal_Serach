"""
PermissionFilteredQuery — FastAPI Depends()-compatible class.

Computes the set of source IDs an authenticated user may access:
  1. Sources with is_public=True (visible to all authenticated users)
  2. Sources with a direct SourceGrant for this user
  3. Sources with a SourceGrant for any group this user belongs to
  4. Admin users see ALL sources (bypass — simplifies admin tooling)

Usage in search endpoints (Phase 13+):
    @router.get("/search")
    def search(pfq: Annotated[PermissionFilteredQuery, Depends()], ...):
        source_ids = pfq.allowed_source_ids
        # Add WHERE files.source_id IN (source_ids) to Qdrant payload filter
"""
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.auth.dependencies import get_current_user
from app.db.base import get_session
from app.db.models import Source, SourceGrant, User, UserGroup


class PermissionFilteredQuery:
    """
    Returns the set of source IDs the authenticated user may access.
    Computed once per request; safe to call allowed_source_ids multiple times.
    """

    def __init__(
        self,
        user: Annotated[User, Depends(get_current_user)],
        session: Annotated[Session, Depends(get_session)],
    ):
        self._user = user
        self._session = session
        self._cached: list[int] | None = None

    @property
    def allowed_source_ids(self) -> list[int]:
        if self._cached is not None:
            return self._cached
        self._cached = self._compute()
        return self._cached

    def _compute(self) -> list[int]:
        # Admins see everything
        if self._user.is_admin:
            all_ids = self._session.execute(select(Source.id)).scalars().all()
            return list(all_ids)

        ids: set[int] = set()

        # 1. Public sources
        public_ids = (
            self._session.execute(
                select(Source.id).where(Source.is_public == True)  # noqa: E712
            )
            .scalars()
            .all()
        )
        ids.update(public_ids)

        # 2. Direct user grants
        direct_ids = (
            self._session.execute(
                select(SourceGrant.source_id).where(SourceGrant.user_id == self._user.id)
            )
            .scalars()
            .all()
        )
        ids.update(direct_ids)

        # 3. Group-based grants
        group_ids = (
            self._session.execute(
                select(UserGroup.group_id).where(UserGroup.user_id == self._user.id)
            )
            .scalars()
            .all()
        )
        if group_ids:
            group_based_ids = (
                self._session.execute(
                    select(SourceGrant.source_id).where(
                        SourceGrant.group_id.in_(group_ids)
                    )
                )
                .scalars()
                .all()
            )
            ids.update(group_based_ids)

        return list(ids)

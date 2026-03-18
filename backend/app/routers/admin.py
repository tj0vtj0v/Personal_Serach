"""Admin CRUD router for user management, group management, and source path registration."""
import json
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import require_admin
from app.auth.password import get_password_hash
from app.db.base import get_session
from app.db.models import Group, Source, SourceGrant, User, UserGroup
from app.indexer.ssh_creds import _CREDS_FILE


# ---------------------------------------------------------------------------
# Pydantic request / response models
# ---------------------------------------------------------------------------


class CreateUserRequest(BaseModel):
    username: str
    password: str
    is_admin: bool = False


class UserResponse(BaseModel):
    id: int
    username: str
    is_admin: bool
    is_active: bool

    model_config = {"from_attributes": True}


class PatchUserRequest(BaseModel):
    is_active: bool | None = None
    is_admin: bool | None = None


class CreateGroupRequest(BaseModel):
    name: str


class GroupResponse(BaseModel):
    id: int
    name: str

    model_config = {"from_attributes": True}


class AddMemberRequest(BaseModel):
    user_id: int


class CreateSourceRequest(BaseModel):
    path: str
    source_type: str = "local"
    hostname: str | None = None
    is_public: bool = False


class SourceResponse(BaseModel):
    id: int
    path: str
    source_type: str
    hostname: str | None
    is_public: bool

    model_config = {"from_attributes": True}


class CreateGrantRequest(BaseModel):
    user_id: int | None = None
    group_id: int | None = None


class GrantResponse(BaseModel):
    id: int
    source_id: int
    user_id: int | None
    group_id: int | None

    model_config = {"from_attributes": True}


class PatchSourceRequest(BaseModel):
    is_public: bool | None = None


class SSHCredentialsRequest(BaseModel):
    host: str
    port: int = 22
    username: str
    key_path: str | None = None
    password: str | None = None


# ---------------------------------------------------------------------------
# Router
# ---------------------------------------------------------------------------

router = APIRouter(prefix="/admin", tags=["admin"])

# ---------------------------------------------------------------------------
# User endpoints
# ---------------------------------------------------------------------------


@router.get("/users", response_model=list[UserResponse])
def list_users(
    _admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
) -> list[User]:
    return list(session.execute(select(User)).scalars().all())


@router.post("/users", response_model=UserResponse, status_code=201)
def create_user(
    body: CreateUserRequest,
    _admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
) -> User:
    existing = session.execute(
        select(User).where(User.username == body.username)
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(status_code=400, detail="Username already exists")

    user = User(
        username=body.username,
        hashed_password=get_password_hash(body.password),
        is_admin=body.is_admin,
        is_active=True,
        created_at=datetime.utcnow(),
    )
    session.add(user)
    session.flush()  # get user.id before commit

    # Auto-add to the "all" group
    all_group = session.execute(select(Group).where(Group.name == "all")).scalar_one_or_none()
    if all_group is not None:
        session.add(UserGroup(user_id=user.id, group_id=all_group.id))

    session.commit()
    session.refresh(user)
    return user


@router.patch("/users/{user_id}", response_model=UserResponse)
def patch_user(
    user_id: int,
    body: PatchUserRequest,
    _admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
) -> User:
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    if body.is_active is not None:
        user.is_active = body.is_active
    if body.is_admin is not None:
        user.is_admin = body.is_admin

    session.commit()
    session.refresh(user)
    return user


# ---------------------------------------------------------------------------
# Group endpoints
# ---------------------------------------------------------------------------


@router.get("/groups", response_model=list[GroupResponse])
def list_groups(
    _admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
) -> list[Group]:
    return list(session.execute(select(Group)).scalars().all())


@router.post("/groups", response_model=GroupResponse, status_code=201)
def create_group(
    body: CreateGroupRequest,
    _admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
) -> Group:
    existing = session.execute(
        select(Group).where(Group.name == body.name)
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(status_code=400, detail="Group name already exists")

    group = Group(name=body.name, created_at=datetime.utcnow())
    session.add(group)
    session.commit()
    session.refresh(group)
    return group


@router.post("/groups/{group_id}/members")
def add_member(
    group_id: int,
    body: AddMemberRequest,
    _admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
) -> dict:
    group = session.get(Group, group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="Group not found")

    user = session.get(User, body.user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    existing = session.execute(
        select(UserGroup).where(
            UserGroup.user_id == body.user_id, UserGroup.group_id == group_id
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(status_code=400, detail="User is already a member of this group")

    ug = UserGroup(user_id=body.user_id, group_id=group_id)
    session.add(ug)
    session.commit()
    return {"ok": True}


@router.delete("/groups/{group_id}/members/{user_id}")
def remove_member(
    group_id: int,
    user_id: int,
    _admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
) -> dict:
    ug = session.execute(
        select(UserGroup).where(
            UserGroup.user_id == user_id, UserGroup.group_id == group_id
        )
    ).scalar_one_or_none()
    if ug is None:
        raise HTTPException(status_code=404, detail="Membership not found")

    session.delete(ug)
    session.commit()
    return {"ok": True}


# ---------------------------------------------------------------------------
# Source endpoints
# ---------------------------------------------------------------------------


@router.get("/sources", response_model=list[SourceResponse])
def list_sources(
    _admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
) -> list[Source]:
    return list(session.execute(select(Source)).scalars().all())


@router.post("/sources", response_model=SourceResponse, status_code=201)
def create_source(
    body: CreateSourceRequest,
    _admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
) -> Source:
    existing = session.execute(
        select(Source).where(Source.path == body.path)
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(status_code=400, detail="Source path already exists")

    source = Source(
        path=body.path,
        source_type=body.source_type,
        hostname=body.hostname,
        is_public=body.is_public,
        created_at=datetime.utcnow(),
    )
    session.add(source)
    session.commit()
    session.refresh(source)
    return source


@router.patch("/sources/{source_id}", response_model=SourceResponse)
def patch_source(
    source_id: int,
    body: PatchSourceRequest,
    _admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
) -> Source:
    source = session.get(Source, source_id)
    if source is None:
        raise HTTPException(status_code=404, detail="Source not found")

    if body.is_public is not None:
        source.is_public = body.is_public
    session.commit()
    session.refresh(source)
    return source


@router.delete("/sources/{source_id}", status_code=204)
def delete_source(
    source_id: int,
    _admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
) -> None:
    source = session.get(Source, source_id)
    if source is None:
        raise HTTPException(status_code=404, detail="Source not found")
    session.delete(source)
    session.commit()


@router.post("/sources/{source_id}/grants", response_model=GrantResponse, status_code=201)
def create_grant(
    source_id: int,
    body: CreateGrantRequest,
    _admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
) -> SourceGrant:
    # Validate: exactly one of user_id or group_id must be provided
    if body.user_id is None and body.group_id is None:
        raise HTTPException(
            status_code=400, detail="Either user_id or group_id must be provided"
        )
    if body.user_id is not None and body.group_id is not None:
        raise HTTPException(
            status_code=400, detail="Provide either user_id or group_id, not both"
        )

    source = session.get(Source, source_id)
    if source is None:
        raise HTTPException(status_code=404, detail="Source not found")

    # Check for duplicate grant
    existing_stmt = select(SourceGrant).where(SourceGrant.source_id == source_id)
    if body.user_id is not None:
        existing_stmt = existing_stmt.where(SourceGrant.user_id == body.user_id)
    else:
        existing_stmt = existing_stmt.where(SourceGrant.group_id == body.group_id)

    existing = session.execute(existing_stmt).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(status_code=400, detail="Grant already exists")

    grant = SourceGrant(
        source_id=source_id,
        user_id=body.user_id,
        group_id=body.group_id,
    )
    session.add(grant)
    session.commit()
    session.refresh(grant)
    return grant


@router.get("/sources/{source_id}/grants", response_model=list[GrantResponse])
def list_grants(
    source_id: int,
    _admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
) -> list[SourceGrant]:
    source = session.get(Source, source_id)
    if source is None:
        raise HTTPException(status_code=404, detail="Source not found")
    return list(
        session.execute(select(SourceGrant).where(SourceGrant.source_id == source_id))
        .scalars()
        .all()
    )


@router.delete("/sources/{source_id}/grants/{grant_id}", status_code=204)
def delete_grant(
    source_id: int,
    grant_id: int,
    _admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
) -> None:
    grant = session.get(SourceGrant, grant_id)
    if grant is None or grant.source_id != source_id:
        raise HTTPException(status_code=404, detail="Grant not found")
    session.delete(grant)
    session.commit()


# ---------------------------------------------------------------------------
# SSH credential endpoints
# ---------------------------------------------------------------------------


@router.post("/sources/{source_id}/ssh-credentials", status_code=204)
def store_ssh_credentials(
    source_id: int,
    body: SSHCredentialsRequest,
    _admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
) -> None:
    source = session.get(Source, source_id)
    if source is None:
        raise HTTPException(status_code=404, detail="Source not found")

    _CREDS_FILE.parent.mkdir(parents=True, exist_ok=True)
    data: dict = {}
    if _CREDS_FILE.exists():
        data = json.loads(_CREDS_FILE.read_text())
    data[str(source_id)] = {
        "host": body.host,
        "port": body.port,
        "username": body.username,
        "key_path": body.key_path,
        "password": body.password,
    }
    _CREDS_FILE.write_text(json.dumps(data, indent=2))

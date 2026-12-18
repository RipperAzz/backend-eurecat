"""Business logic for users, authentication, and parent-child relationships."""

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    generate_provisional_name,
    hash_password,
    verify_password,
)
from app.features.users.models import User, UserRelation
from app.features.users.schemas import (
    LoginResponse,
    UserProfileResponse,
    UserRegisterRequest,
    UserRelationResponse,
    UserSummary,
    UserUpdateRequest,
)


def get_user_or_404(db: Session, user_id: int) -> User:
    """Fetch a user by ID or raise 404 Not Found."""
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


def register_user(db: Session, payload: UserRegisterRequest) -> User:
    """Create a new user after checking email and DNI uniqueness."""
    if db.scalar(select(User).where(User.email == payload.email)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    if payload.dni and db.scalar(select(User).where(User.dni == payload.dni)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="DNI already registered")

    resolved_name = (payload.name or "").strip() or generate_provisional_name()
    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        name=resolved_name,
        dni=payload.dni,
        birth_date=payload.birth_date,
        diseases=payload.diseases,
        sports=payload.sports,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(db: Session, email: str, password: str) -> LoginResponse:
    """Validate credentials and issue a prototype access token."""
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    token = create_access_token(user.id, user.email)
    return LoginResponse(access_token=token, user=UserSummary.model_validate(user))


def get_parent_ids(db: Session, child_id: int) -> list[int]:
    """Return all parent/tutor user IDs linked to a child user."""
    stmt = select(UserRelation.parent_id).where(UserRelation.child_id == child_id)
    return list(db.scalars(stmt).all())


def get_user_profile(db: Session, user_id: int) -> UserProfileResponse:
    """Return a user's profile with calculated age and linked children/parents."""
    user = get_user_or_404(db, user_id)

    children_stmt = (
        select(User)
        .join(UserRelation, UserRelation.child_id == User.id)
        .where(UserRelation.parent_id == user_id)
        .order_by(User.id)
    )
    parents_stmt = (
        select(User)
        .join(UserRelation, UserRelation.parent_id == User.id)
        .where(UserRelation.child_id == user_id)
        .order_by(User.id)
    )

    children = [UserSummary.model_validate(c) for c in db.scalars(children_stmt).all()]
    parents = [UserSummary.model_validate(p) for p in db.scalars(parents_stmt).all()]

    base = UserSummary.model_validate(user)
    return UserProfileResponse(**base.model_dump(), children=children, parents=parents)


def link_parent_child(db: Session, parent_id: int, child_id: int) -> UserRelationResponse:
    """Link a parent/tutor user to a supervised child user."""
    if parent_id == child_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A user cannot be linked as their own child",
        )

    get_user_or_404(db, parent_id)
    get_user_or_404(db, child_id)

    existing = db.scalar(
        select(UserRelation).where(
            UserRelation.parent_id == parent_id,
            UserRelation.child_id == child_id,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Parent-child relation already exists",
        )

    relation = UserRelation(parent_id=parent_id, child_id=child_id)
    db.add(relation)
    db.commit()
    db.refresh(relation)

    return UserRelationResponse(
        parent_id=relation.parent_id,
        child_id=relation.child_id,
        created_at=relation.created_at,
        message="Parent-child supervision link created",
    )


def update_user(
    db: Session, user_id: int, payload: UserUpdateRequest
) -> UserProfileResponse:
    """Update a user's personal profile, diseases, or sports lists."""
    user = get_user_or_404(db, user_id)
    updates = payload.model_dump(exclude_unset=True)

    if "email" in updates and updates["email"] is not None:
        new_email = updates["email"]
        existing = db.scalar(
            select(User).where(User.email == new_email, User.id != user_id)
        )
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email already registered",
            )
        user.email = new_email

    if "dni" in updates:
        new_dni = updates["dni"]
        if new_dni is not None:
            existing = db.scalar(
                select(User).where(User.dni == new_dni, User.id != user_id)
            )
            if existing is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="DNI already registered",
                )
        user.dni = new_dni

    if "name" in updates and updates["name"] is not None:
        cleaned_name = updates["name"].strip()
        if cleaned_name:
            user.name = cleaned_name

    if "birth_date" in updates and updates["birth_date"] is not None:
        user.birth_date = updates["birth_date"]

    if "diseases" in updates and updates["diseases"] is not None:
        user.diseases = updates["diseases"]

    if "sports" in updates and updates["sports"] is not None:
        user.sports = updates["sports"]

    db.commit()
    db.refresh(user)
    return get_user_profile(db, user_id)

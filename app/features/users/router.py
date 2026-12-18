"""REST endpoints for user registration, login, profile, and parent-child links."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.features.users import service
from app.features.users.schemas import (
    LoginResponse,
    UserLoginRequest,
    UserProfileResponse,
    UserRegisterRequest,
    UserRelationResponse,
    UserSummary,
    UserUpdateRequest,
)

router = APIRouter(prefix="/users", tags=["users"])


@router.post("/register", response_model=UserSummary, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegisterRequest, db: Session = Depends(get_db)) -> UserSummary:
    """Register a new user with birth_date, medical conditions, and sports."""
    user = service.register_user(db, payload)
    return UserSummary.model_validate(user)


@router.post("/login", response_model=LoginResponse)
def login(payload: UserLoginRequest, db: Session = Depends(get_db)) -> LoginResponse:
    """Authenticate an existing user by email and password."""
    return service.authenticate_user(db, payload.email, payload.password)


@router.get("/{user_id}", response_model=UserProfileResponse)
def get_profile(user_id: int, db: Session = Depends(get_db)) -> UserProfileResponse:
    """Fetch user profile with dynamically calculated age and linked relatives."""
    return service.get_user_profile(db, user_id)


@router.post(
    "/{user_id}/children/{child_id}",
    response_model=UserRelationResponse,
    status_code=status.HTTP_201_CREATED,
)
def link_child(
    user_id: int,
    child_id: int,
    db: Session = Depends(get_db),
) -> UserRelationResponse:
    """Link user_id (parent/tutor) to child_id (supervised wearer)."""
    return service.link_parent_child(db, parent_id=user_id, child_id=child_id)


@router.put("/{user_id}", response_model=UserProfileResponse)
@router.patch("/{user_id}", response_model=UserProfileResponse)
def update_profile(
    user_id: int,
    payload: UserUpdateRequest,
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    """Update personal details, medical conditions (malalties), or sports."""
    return service.update_user(db, user_id=user_id, payload=payload)

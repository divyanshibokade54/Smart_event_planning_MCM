
from fastapi import Depends, FastAPI, HTTPException, status
from pydantic import BaseModel, field_validator, EmailStr
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database.connection import get_db
from database.models import User, UserRole
from services.auth_service import register_user, reset_password


app = FastAPI(
    title="Medical Camp Management API",
    description="REST API for managing Medical Camp user accounts.",
    version="1.0.0",
)


# --------------------------------------------------
# REQUEST MODELS
# --------------------------------------------------

class UserCreate(BaseModel):
    """Request model for creating a user."""

    full_name: str
    email: EmailStr
    password: str
    role: UserRole
    phone: str | None = None


class UserPut(BaseModel):
    """Complete set of editable user fields required by PUT."""

    user_name: str
    email: EmailStr
    phone: str | None = None
    role: UserRole
    is_active: bool = True


class UserPatch(BaseModel):
    """Optional fields for partial user updates with PATCH."""

    user_name: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    role: UserRole | None = None
    is_active: bool | None = None

    @field_validator("user_name", "email", "role", "is_active")
    @classmethod
    def required_values_cannot_be_null(cls, value):
        if value is None:
            raise ValueError("This field cannot be null")
        return value


class PasswordReset(BaseModel):
    """Request model for resetting a user's password."""

    new_password: str


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def _user_json(user: User) -> dict:
    """Return public user details without exposing password hashes."""

    return {
        "id": user.id,
        "user_name": user.full_name,
        "email": user.email,
        "phone": user.phone,
        "role": user.role.value,
        "is_active": user.is_active,
    }


def _find_user_or_404(db: Session, user_id: int) -> User:
    """Find a user or return HTTP 404."""

    user = db.get(User, user_id)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    return user


def _save_user(db: Session, user: User) -> dict:
    """Save user changes and handle duplicate email errors."""

    try:
        db.commit()
        db.refresh(user)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with that email already exists",
        )

    return _user_json(user)


# --------------------------------------------------
# HOME ENDPOINT
# --------------------------------------------------

@app.get("/")
def home():
    return {
        "message": "Medical Camp Management API is running successfully"
    }


# --------------------------------------------------
# CREATE USER
# --------------------------------------------------

@app.post("/users", status_code=status.HTTP_201_CREATED)
def create_user(
    details: UserCreate,
    db: Session = Depends(get_db),
):
    """Create a new user account using existing authentication logic."""

    try:
        user = register_user(
            db=db,
            full_name=details.full_name,
            email=str(details.email),
            password=details.password,
            role=details.role,
            phone=details.phone,
            actor_role=UserRole.ADMIN,
        )

        return _user_json(user)

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )


# --------------------------------------------------
# GET ALL USERS
# --------------------------------------------------

@app.get("/users")
def get_users(db: Session = Depends(get_db)):
    """Retrieve all registered user accounts."""

    users = db.scalars(
        select(User).order_by(User.id)
    ).all()

    return [_user_json(user) for user in users]


# --------------------------------------------------
# REPLACE USER DETAILS
# --------------------------------------------------

@app.put("/users/{user_id}")
def replace_user(
    user_id: int,
    details: UserPut,
    db: Session = Depends(get_db),
):
    """Replace editable fields of an existing user."""

    user = _find_user_or_404(db, user_id)

    user.full_name = details.user_name
    user.email = str(details.email)
    user.phone = details.phone
    user.role = details.role
    user.is_active = details.is_active

    return _save_user(db, user)


# --------------------------------------------------
# PARTIALLY UPDATE USER
# --------------------------------------------------

@app.patch("/users/{user_id}")
def update_user(
    user_id: int,
    details: UserPatch,
    db: Session = Depends(get_db),
):
    """Update only the fields supplied in the request."""

    user = _find_user_or_404(db, user_id)

    changes = details.model_dump(
        exclude_unset=True
    )

    if "user_name" in changes:
        user.full_name = changes.pop("user_name")

    if "email" in changes and changes["email"] is not None:
        changes["email"] = str(changes["email"])

    for field, value in changes.items():
        setattr(user, field, value)

    return _save_user(db, user)


# --------------------------------------------------
# RESET USER PASSWORD
# --------------------------------------------------

@app.patch("/users/{user_id}/password")
def change_user_password(
    user_id: int,
    details: PasswordReset,
    db: Session = Depends(get_db),
):
    """Reset a user's password using existing password hashing."""

    try:
        reset_password(
            db,
            user_id,
            details.new_password,
        )

        return {
            "message": "Password reset successfully"
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )


# --------------------------------------------------
# DELETE USER
# --------------------------------------------------

@app.delete("/users/{user_id}")
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
):
    """Delete an existing user account."""

    user = _find_user_or_404(db, user_id)

    db.delete(user)
    db.commit()

    return {
        "message": f"User {user_id} deleted successfully"
    }

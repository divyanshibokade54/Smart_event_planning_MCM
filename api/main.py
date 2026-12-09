from fastapi import Depends, FastAPI, HTTPException, status
from pydantic import BaseModel, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database.connection import get_db
from database.models import User, UserRole

app = FastAPI()


class UserPut(BaseModel):
    """Complete set of editable user fields required by PUT."""

    user_name: str
    email: str
    phone: str | None = None
    role: UserRole
    is_active: bool = True


class UserPatch(BaseModel):
    """Optional fields for partial user updates with PATCH."""

    user_name: str | None = None
    email: str | None = None
    phone: str | None = None
    role: UserRole | None = None
    is_active: bool | None = None

    @field_validator("user_name", "email", "role", "is_active")
    @classmethod
    def required_values_cannot_be_null(cls, value):
        if value is None:
            raise ValueError("This field cannot be null")
        return value


def _user_json(user: User) -> dict:
    """Return public user fields without exposing the password hash."""
    return {
        "id": user.id,
        "user_name": user.full_name,
        "email": user.email,
        "phone": user.phone,
        "role": user.role.value,
        "is_active": user.is_active,
    }


def _find_user_or_404(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


def _save_user(db: Session, user: User) -> dict:
    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="A user with that email already exists")
    return _user_json(user)


@app.get("/")
def home():
    return {"message": "User API is running successfully"}


@app.get("/users")
def get_users(db: Session = Depends(get_db)):
    users = db.scalars(select(User).order_by(User.id)).all()
    return [_user_json(user) for user in users]


@app.put("/users/{user_id}")
def replace_user(user_id: int, details: UserPut, db: Session = Depends(get_db)):
    """Replace the editable fields of an existing user."""
    user = _find_user_or_404(db, user_id)
    user.full_name = details.user_name
    user.email = details.email
    user.phone = details.phone
    user.role = details.role
    user.is_active = details.is_active
    return _save_user(db, user)


@app.patch("/users/{user_id}")
def update_user(user_id: int, details: UserPatch, db: Session = Depends(get_db)):
    """Update only the fields supplied in the request."""
    user = _find_user_or_404(db, user_id)
    changes = details.model_dump(exclude_unset=True)
    if "user_name" in changes:
        user.full_name = changes.pop("user_name")
    for field, value in changes.items():
        setattr(user, field, value)
    return _save_user(db, user)


@app.delete("/users/{user_id}", status_code=status.HTTP_200_OK)
def delete_user(user_id: int, db: Session = Depends(get_db)):
    """Delete an existing user."""
    user = _find_user_or_404(db, user_id)
    db.delete(user)
    db.commit()
    return {"message": f"User {user_id} deleted successfully"}

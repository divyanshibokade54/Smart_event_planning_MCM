"""Authentication service tests using an isolated in-memory database."""

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from database.connection import Base
from database.models import UserRole
from services.auth_service import authenticate, change_password, register_user


@pytest.fixture
def db() -> Session:
    """Create a clean database for authentication tests."""
    test_engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})

    @event.listens_for(test_engine, "connect")
    def enable_foreign_keys(dbapi_connection, connection_record) -> None:
        del connection_record
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(test_engine)
    test_session = sessionmaker(bind=test_engine, expire_on_commit=False)
    with test_session() as session:
        yield session
    Base.metadata.drop_all(test_engine)


def test_patient_login_and_wrong_password(db: Session):
    """A registered patient can log in, but a wrong password cannot."""
    user = register_user(db, "Asha Rao", "asha@example.com", "secret123", phone="+911111111111")

    assert authenticate(db, "asha@example.com", "secret123").id == user.id
    assert authenticate(db, "asha@example.com", "wrong123") is None
    assert user.role == UserRole.PATIENT
    assert user.patient_profile is not None


def test_only_admin_can_create_privileged_account(db: Session):
    """Privileged accounts cannot be created by an untrusted caller."""
    with pytest.raises(ValueError, match="Only an admin"):
        register_user(db, "Doctor", "doctor@example.com", "secret123", role=UserRole.DOCTOR)

    admin = register_user(db, "Admin", "admin@example.com", "secret123", role=UserRole.ADMIN, actor_role=UserRole.ADMIN)
    doctor = register_user(
        db,
        "Doctor",
        "doctor@example.com",
        "secret123",
        role=UserRole.DOCTOR,
        actor_role=admin.role,
    )
    assert doctor.role == UserRole.DOCTOR


def test_change_password(db: Session):
    """A user must know the old password before changing it."""
    user = register_user(db, "Asha Rao", "asha@example.com", "secret123", phone="+911111111111")
    change_password(db, user.id, "secret123", "newsecret123")

    assert authenticate(db, "asha@example.com", "newsecret123") is not None
    assert authenticate(db, "asha@example.com", "secret123") is None

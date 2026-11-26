"""Tests for patient ownership enforcement."""

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from database.connection import Base
from services.auth_service import register_user
from services.patient_service import get_own_profile


@pytest.fixture
def db() -> Session:
    """Create a clean database for ownership tests."""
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


def test_patient_cannot_read_another_patient_profile(db: Session):
    """The service rejects cross-patient profile access."""
    first = register_user(db, "Asha Rao", "asha@example.com", "secret123", phone="+911111111111")
    second = register_user(db, "Ravi Rao", "ravi@example.com", "secret123", phone="+922222222222")

    with pytest.raises(ValueError, match="only their own data"):
        get_own_profile(db, second.patient_profile.id, first.patient_profile.id)

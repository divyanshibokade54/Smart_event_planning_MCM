"""Smart queue rules and queue state transitions.

The values in :data:`QUEUE_SETTINGS` are intentionally kept together so an
administrator can tune the queue without hunting through the service code.
"""

from datetime import datetime, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from crud.queue import create_token, get_all_tokens, get_token_by_id, update_token
from database.models import (
    CampType,
    Consultation,
    Doctor,
    DoctorAllocation,
    MedicalCamp,
    PatientRegistration,
    RegistrationStatus,
    Token,
    TokenPriority,
    TokenStatus,
    User,
)


QUEUE_SETTINGS: dict[str, int] = {
    "aging_minutes": 45,
    "no_show_minutes": 10,
    "default_consultation_minutes": 10,
}

PRIORITY_ORDER = {
    TokenPriority.EMERGENCY: 0,
    TokenPriority.URGENT: 1,
    TokenPriority.SENIOR: 2,
    TokenPriority.NORMAL: 3,
}

SPECIALIZATION_FOR_CAMP = {
    CampType.GENERAL: "general medicine",
    CampType.EYE: "ophthalmology",
    CampType.DENTAL: "dentistry",
    CampType.WOMENS_HEALTH: "gynecology",
    CampType.PEDIATRIC: "pediatrics",
    CampType.CARDIAC: "cardiology",
}


def _now() -> datetime:
    return datetime.now()


def _effective_priority(token: Token, now: datetime | None = None) -> TokenPriority:
    """Return the priority used by the live queue without rewriting triage data."""
    if token.priority != TokenPriority.NORMAL or token.status != TokenStatus.WAITING:
        return token.priority
    now = now or _now()
    issued_at = token.issued_at or now
    age_minutes = (now - issued_at).total_seconds() / 60
    if age_minutes >= QUEUE_SETTINGS["aging_minutes"]:
        return TokenPriority.SENIOR
    return TokenPriority.NORMAL


def _ordered_tokens(tokens: list[Token], now: datetime | None = None) -> list[Token]:
    now = now or _now()
    return sorted(
        tokens,
        key=lambda token: (
            PRIORITY_ORDER[_effective_priority(token, now)],
            token.token_number,
        ),
    )


def get_queue(db: Session, camp_id: int) -> list[Token]:
    """Return the live waiting/in-consultation queue in smart order."""
    tokens = list(
        db.scalars(
            select(Token).where(
                Token.camp_id == camp_id,
                Token.status.in_((TokenStatus.WAITING, TokenStatus.IN_CONSULTATION)),
            )
        ).all()
    )
    return _ordered_tokens(tokens)


def _active_allocated_doctors(db: Session, camp_id: int) -> list[Doctor]:
    """Return allocated doctors who can currently receive queue work."""
    statement = (
        select(Doctor)
        .join(DoctorAllocation, DoctorAllocation.doctor_id == Doctor.id)
        .outerjoin(User, User.id == Doctor.user_id)
        .where(
            DoctorAllocation.camp_id == camp_id,
            Doctor.is_active.is_(True),
            or_(Doctor.user_id.is_(None), User.is_active.is_(True)),
        )
        .order_by(Doctor.id)
    )
    return list(db.scalars(statement).all())


def _doctor_queue_length(db: Session, doctor_id: int, camp_id: int) -> int:
    return int(
        db.scalar(
            select(func.count(Token.id)).where(
                Token.doctor_id == doctor_id,
                Token.camp_id == camp_id,
                Token.status.in_((TokenStatus.WAITING, TokenStatus.IN_CONSULTATION)),
            )
        )
        or 0
    )


def _specialization_matches(doctor: Doctor, camp: MedicalCamp) -> bool:
    expected = SPECIALIZATION_FOR_CAMP.get(camp.camp_type)
    actual = (doctor.specialization.name if doctor.specialization else "").strip().lower()
    return bool(expected and actual == expected)


def _pick_doctor(db: Session, camp_id: int) -> Doctor:
    camp = db.get(MedicalCamp, camp_id)
    if camp is None:
        raise ValueError("Camp not found")
    doctors = _active_allocated_doctors(db, camp_id)
    if not doctors:
        raise ValueError("No active doctor is allocated to this camp")
    matching = [doctor for doctor in doctors if _specialization_matches(doctor, camp)]
    candidates = matching or doctors
    return min(candidates, key=lambda doctor: (_doctor_queue_length(db, doctor.id, camp_id), doctor.id))


def generate_token(
    db: Session,
    registration_id: int,
    priority: TokenPriority = TokenPriority.NORMAL,
    *,
    camp_id: int | None = None,
    commit: bool = True,
) -> Token:
    """Issue the next token number for a registration.

    The camp row is selected for update before reading ``max(token_number)``.
    This serializes generators on databases that support row locks, while the
    unique camp/number constraint remains the final duplicate safeguard.
    Set ``commit=False`` when this function is part of a larger transaction,
    as it is during B2 registration.
    """
    registration = db.get(PatientRegistration, registration_id)
    if registration is None:
        raise ValueError("Registration not found")
    resolved_camp_id = camp_id if camp_id is not None else registration.camp_id
    if registration.camp_id != resolved_camp_id:
        raise ValueError("Token camp must match the registration camp")
    camp = db.get(MedicalCamp, resolved_camp_id)
    if camp is None:
        raise ValueError("Camp not found")
    if db.scalar(select(Token.id).where(Token.registration_id == registration_id)) is not None:
        raise ValueError("This registration already has a token")

    db.execute(
        select(MedicalCamp.id)
        .where(MedicalCamp.id == resolved_camp_id)
        .with_for_update()
    ).scalar_one()
    current_max = db.scalar(
        select(func.max(Token.token_number)).where(Token.camp_id == resolved_camp_id)
    ) or 0
    token = Token(
        registration_id=registration_id,
        camp_id=resolved_camp_id,
        token_number=int(current_max) + 1,
        priority=priority,
        status=TokenStatus.WAITING,
    )
    db.add(token)
    db.flush()
    _refresh_expected_call_times(db, resolved_camp_id)
    if commit:
        db.commit()
        db.refresh(token)
    return token


def assign_doctor(
    db: Session,
    camp_id: int,
    token_id: int | None = None,
    *,
    commit: bool = True,
) -> Doctor:
    """Pick the shortest active allocated doctor, preferring camp specialty."""
    doctor = _pick_doctor(db, camp_id)
    if token_id is not None:
        token = db.get(Token, token_id)
        if token is None:
            raise ValueError("Token not found")
        if token.camp_id != camp_id:
            raise ValueError("Token and camp must match")
        token.doctor_id = doctor.id
        db.flush()
    if commit:
        db.commit()
        db.refresh(doctor)
    return doctor


def _expire_no_shows(db: Session, camp_id: int | None = None, now: datetime | None = None) -> list[Token]:
    now = now or _now()
    cutoff = now - timedelta(minutes=QUEUE_SETTINGS["no_show_minutes"])
    statement = select(Token).where(
        Token.status == TokenStatus.IN_CONSULTATION,
        Token.called_at.is_not(None),
        Token.called_at <= cutoff,
    )
    if camp_id is not None:
        statement = statement.where(Token.camp_id == camp_id)
    expired = list(db.scalars(statement).all())
    for token in expired:
        token.status = TokenStatus.SKIPPED
    return expired


def expire_no_show_tokens(db: Session, camp_id: int | None = None) -> list[Token]:
    """Mark called patients past the no-show limit as skipped."""
    expired = _expire_no_shows(db, camp_id)
    db.commit()
    return expired


def call_next(db: Session, camp_id: int, doctor_id: int) -> Token:
    """Expire no-shows and call the next token for one allocated doctor."""
    camp = db.get(MedicalCamp, camp_id)
    if camp is None:
        raise ValueError("Camp not found")
    doctor = db.get(Doctor, doctor_id)
    if doctor is None or all(item.id != doctor.id for item in _active_allocated_doctors(db, camp_id)):
        raise ValueError("Doctor is not active and allocated to this camp")

    _expire_no_shows(db, camp_id)
    if db.scalar(
        select(Token.id).where(
            Token.camp_id == camp_id,
            Token.doctor_id == doctor_id,
            Token.status == TokenStatus.IN_CONSULTATION,
        )
    ) is not None:
        raise ValueError("Doctor already has a patient in consultation")
    waiting = [token for token in get_queue(db, camp_id) if token.status == TokenStatus.WAITING]
    if not waiting:
        db.commit()
        raise ValueError("No patients are waiting")
    token = waiting[0]
    now = _now()
    token.doctor_id = doctor_id
    token.status = TokenStatus.IN_CONSULTATION
    token.called_at = now
    token.expected_call_time = now
    db.commit()
    db.refresh(token)
    return token


def complete_token(db: Session, token_id: int) -> Token:
    """Complete a called token and close its registration."""
    token = db.get(Token, token_id)
    if token is None:
        raise ValueError("Token not found")
    if token.status != TokenStatus.IN_CONSULTATION:
        raise ValueError("Only a patient in consultation can be completed")
    token.status = TokenStatus.COMPLETED
    token.completed_at = _now()
    token.registration.status = RegistrationStatus.COMPLETED
    db.commit()
    db.refresh(token)
    return token


def skip_token(db: Session, token_id: int) -> Token:
    """Skip a waiting or called token."""
    token = db.get(Token, token_id)
    if token is None:
        raise ValueError("Token not found")
    if token.status not in {TokenStatus.WAITING, TokenStatus.IN_CONSULTATION}:
        raise ValueError("Only waiting or called tokens can be skipped")
    token.status = TokenStatus.SKIPPED
    db.commit()
    db.refresh(token)
    return token


def _consultation_average(db: Session, camp_id: int, doctors: list[Doctor]) -> tuple[float, str]:
    consultations = list(
        db.scalars(
            select(Consultation)
            .join(PatientRegistration, PatientRegistration.id == Consultation.registration_id)
            .where(
                PatientRegistration.camp_id == camp_id,
                Consultation.started_at.is_not(None),
                Consultation.ended_at.is_not(None),
            )
        ).all()
    )
    durations = [
        max(0.0, (item.ended_at - item.started_at).total_seconds() / 60)
        for item in consultations
        if item.started_at is not None and item.ended_at is not None
    ]
    if len(durations) >= 10:
        return sum(durations) / len(durations), "the average of completed consultations"
    configured = [doctor.avg_consultation_minutes for doctor in doctors if doctor.avg_consultation_minutes > 0]
    average = sum(configured) / len(configured) if configured else QUEUE_SETTINGS["default_consultation_minutes"]
    return average, "the configured doctor consultation average"


def _refresh_expected_call_times(db: Session, camp_id: int, now: datetime | None = None) -> None:
    now = now or _now()
    doctors = _active_allocated_doctors(db, camp_id)
    waiting = [token for token in get_queue(db, camp_id) if token.status == TokenStatus.WAITING]
    if not doctors:
        for token in waiting:
            token.expected_call_time = None
        return
    average, _ = _consultation_average(db, camp_id, doctors)
    for index, token in enumerate(waiting):
        token.expected_call_time = now + timedelta(minutes=(index * average / len(doctors)))


def predict_waiting_time(db: Session, token_id: int) -> tuple[float, str]:
    """Estimate a token's wait using live queue position and doctor capacity."""
    token = db.get(Token, token_id)
    if token is None:
        raise ValueError("Token not found")
    if token.status not in {TokenStatus.WAITING, TokenStatus.IN_CONSULTATION}:
        return 0.0, "This token is no longer waiting."
    doctors = _active_allocated_doctors(db, token.camp_id)
    active_doctors = len(doctors)
    if active_doctors == 0:
        return 0.0, "No active doctor is allocated, so a wait cannot be estimated."
    queue = get_queue(db, token.camp_id)
    try:
        position = next(index for index, item in enumerate(queue) if item.id == token.id)
    except StopIteration:
        position = 0
    average, source = _consultation_average(db, token.camp_id, doctors)
    minutes = round(position * average / active_doctors, 2)
    explanation = (
        f"{position} token(s) ahead × {average:.1f} minutes ÷ "
        f"{active_doctors} active doctor(s) = {minutes:.1f} minutes ({source})."
    )
    return minutes, explanation


def find_idle_doctors_with_waiting_patients(
    db: Session,
    camp_id: int | None = None,
) -> list[dict[str, object]]:
    """Return admin flags where an idle doctor has patients waiting."""
    camp_ids = [camp_id] if camp_id is not None else [
        item[0] for item in db.execute(select(DoctorAllocation.camp_id).distinct()).all()
    ]
    flags: list[dict[str, object]] = []
    for current_camp_id in camp_ids:
        doctors = _active_allocated_doctors(db, current_camp_id)
        waiting = [token for token in get_queue(db, current_camp_id) if token.status == TokenStatus.WAITING]
        for doctor in doctors:
            busy = db.scalar(
                select(Token.id).where(
                    Token.camp_id == current_camp_id,
                    Token.doctor_id == doctor.id,
                    Token.status == TokenStatus.IN_CONSULTATION,
                )
            )
            if busy is None and waiting:
                flags.append(
                    {
                        "camp_id": current_camp_id,
                        "doctor_id": doctor.id,
                        "doctor": doctor,
                        "waiting_patients": len(waiting),
                        "message": f"{doctor.full_name} is idle with {len(waiting)} patient(s) waiting.",
                    }
                )
    return flags


__all__ = [
    "QUEUE_SETTINGS",
    "assign_doctor",
    "call_next",
    "complete_token",
    "create_token",
    "expire_no_show_tokens",
    "find_idle_doctors_with_waiting_patients",
    "generate_token",
    "get_all_tokens",
    "get_queue",
    "get_token_by_id",
    "predict_waiting_time",
    "skip_token",
    "update_token",
]

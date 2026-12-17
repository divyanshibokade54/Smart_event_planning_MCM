
from databse.connection import SessionLocal
from databse.models import User
from services.auth_service import verify_password

accounts = [
    ("admin@medicalcamp.local", "admin123"),
    ("coordinator@medicalcamp.local", "coord123"),
    ("doctor@medicalcamp.local", "doctor123"),
    ("patient@medicalcamp.local", "patient123"),
]

with SessionLocal() as db:
    for email, password in accounts:
        user = db.query(User).filter(User.email == email).first()

        if user is None:
            print(email, "USER NOT FOUND")
        else:
            print("\nEmail:", user.email)
            print("Role:", user.role)
            print("Active:", user.is_active)
            print("Password matches:", verify_password(password, user.password_hash))

# Chapter: Medical Camp Management Project Report

## 1. Project Overview

The project is a focused version of the **Smart Event Planning Platform with Resource Coordination System**. The selected event domain is **Medical Camp Management**.

The system is designed to manage medical camps, locations, patients, OPD/IPD registrations, doctors, resources, staff, beds, admissions, queue tokens, consultations, and emergency alerts.

The main objective is to replace manual registers and scattered information with a structured database and a simple Streamlit interface.

## 2. Technology Stack

- Python 3.10+
- SQLite for local relational data storage
- SQLAlchemy 2.0 ORM for database communication
- Streamlit for the frontend and dashboard
- pandas for displaying and preparing tabular data
- Plotly planned for future analytics charts
- pytest for automated testing
- Git and GitHub for version control

FastAPI and authentication are planned for later phases and are not part of the current implementation.

## 3. System Architecture

```text
Streamlit Frontend
        ↓
CRUD Layer
        ↓
SQLAlchemy ORM
        ↓
SQLite Database
        ↓
medical_camp.db
```

Streamlit pages call CRUD functions. CRUD functions use SQLAlchemy sessions to read and write the SQLite database. The pages do not contain raw SQL queries.

## 4. Database Location and Management

The local database file is:

```text
Event Planning/medical_camp.db
```

The database URL is configured in `config.py`. The default database is SQLite because it is easy to use locally and does not require a separate database server.

The database file is ignored by Git. The schema can be recreated using `database/reset_db.py`, and sample records can be inserted using `database/seed_data.py`.

Before schema changes, the database is backed up in the `backups/` folder.

## 5. SQLAlchemy ORM

SQLAlchemy ORM connects Python classes with database tables.

```python
class Patient(Base):
    __tablename__ = "patients"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(30))
```

This class represents the `patients` table. Python classes represent tables, objects represent rows, and class attributes represent columns.

The project uses SQLAlchemy 2.0 queries such as:

```python
statement = select(Patient)
patients = db.scalars(statement).all()
```

## 6. Database Tables

The project defines 19 tables.

### Core tables

- `users` — system users and roles
- `locations` — medical camp locations
- `medical_camps` — camp details, schedule, capacity, and status

### Patient tables

- `patients` — personal patient information
- `patient_registrations` — patient registration for a camp
- `tokens` — digital queue tokens

### Doctor tables

- `specializations` — doctor specializations
- `doctors` — doctor profiles
- `doctor_availability` — doctor dates and available time ranges
- `doctor_allocations` — doctors assigned to camps

### Care tables

- `consultations` — diagnosis, prescription, and notes
- `beds` — beds available at camps
- `admissions` — inpatient bed admissions

### Resource tables

- `resources` — medicines, equipment, and logistics
- `resource_allocations` — resources assigned to camps
- `staff` — nurses, pharmacists, and volunteers
- `staff_allocations` — staff assigned to camps

### Emergency tables

- `emergency_alerts` — emergency records
- `alert_notifications` — alert recipients

## 7. Important Relationships

```text
locations
    ↓
medical_camps
    ├── patient_registrations
    ├── tokens
    ├── doctor_allocations
    ├── beds
    ├── resource_allocations
    ├── staff_allocations
    └── emergency_alerts
```

The patient care relationship is:

```text
Patient
    ↓
Patient Registration
    ├── OUTPATIENT → Consultation
    └── INPATIENT  → Admission → Bed
```

Primary keys uniquely identify records. Foreign keys connect records between tables.

SQLite foreign-key protection is enabled using:

```sql
PRAGMA foreign_keys=ON
```

## 8. OPD and IPD Rules

Patients are classified during registration as either:

- `OUTPATIENT` — receives consultation and prescription, then leaves
- `INPATIENT` — is admitted for observation or serious care and receives a bed

The `patient_type` field is stored in `patient_registrations`.

## 9. CRUD Layer

CRUD means Create, Read, Update, and Delete.

The CRUD modules are:

- `crud/camps.py` — locations and medical camps
- `crud/patients.py` — patients and registrations
- `crud/doctors.py` — doctors, specializations, availability, and allocations
- `crud/resources.py` — resources, staff, and allocations
- `crud/emergency.py` — alerts and notifications
- `crud/queue.py` — basic queue tokens
- `crud/care.py` — consultations, beds, and admissions

The CRUD layer validates important business rules:

- Duplicate patient registration is blocked.
- Camp capacity cannot be exceeded.
- Resource quantity cannot become negative.
- Occupied beds cannot be assigned again.
- Invalid patient age is rejected.
- Duplicate doctor and staff allocations are rejected.

Database writes use commit and refresh. If an `IntegrityError` occurs, the transaction is rolled back and a readable `ValueError` is raised.

## 10. Seed Data

`database/seed_data.py` creates repeatable demonstration data.

The expected seeded dataset contains:

| Table | Entries |
|---|---:|
| Users | 4 |
| Locations | 3 |
| Medical camps | 4 |
| Specializations | 6 |
| Doctors | 8 |
| Doctor availability | 16 |
| Doctor allocations | 8 |
| Patients | 40 |
| Patient registrations | 60 |
| Tokens | 40 |
| Consultations | 20 |
| Beds | 40 |
| Admissions | 5 |
| Resources | 15 |
| Resource allocations | 4 |
| Staff | 10 |
| Staff allocations | 10 |
| Emergency alerts | 2 |
| Alert notifications | 4 |

The seed script is idempotent. Running it again does not duplicate existing records.

## 11. Streamlit Frontend

`app.py` is the home dashboard. It displays live values from the database:

- Total camps
- Patients registered
- OPD registrations
- IPD registrations
- Active doctors
- Low-stock resources
- Open emergency alerts

Streamlit pages are:

- `pages/1_Camps.py` — create, view, edit, and delete camps and locations
- `pages/2_Patient_Registration.py` — register OPD/IPD patients and manage registrations
- `pages/3_Doctors.py` — manage doctors, specializations, availability, and allocations
- `pages/4_Resources.py` — manage resources, allocations, and low-stock items

`utils/db_session.py` caches the SQLAlchemy engine using `st.cache_resource` and creates a fresh session for each page execution.

## 12. Testing

Tests are located in `tests/test_crud.py`. They use an in-memory SQLite database so that the actual project database is not changed during testing.

The tests cover:

- Duplicate registration prevention
- Camp capacity validation
- Negative resource stock prevention
- Occupied-bed validation
- Patient update and delete
- Camp update and summary

Current result:

```text
6 passed
```

## 13. Database Error Management

The database is managed using:

1. Primary keys and foreign keys
2. Unique constraints
3. Check constraints
4. SQLite foreign-key enforcement
5. Transaction commit and rollback
6. Idempotent seed data
7. Database backup before schema changes
8. Automated CRUD tests

SQLite `create_all()` creates missing tables but does not modify columns in existing tables. Therefore, `reset_db.py` is used for seed-only databases after confirmation.

## 14. Project Phases

### Phase 1A — Database Schema

- Designed 19 ORM tables
- Added primary keys and foreign keys
- Added relationships and constraints
- Enabled SQLite foreign keys
- Added database reset and initialization scripts

### Phase 1B — CRUD and Seed Data

- Created CRUD modules
- Added business validations
- Added idempotent seed data
- Added six pytest tests

### Phase 1C — Streamlit Integration

- Replaced hardcoded dashboard values
- Added database session helper
- Created four Streamlit pages
- Added forms, tables, edit controls, and delete controls

## 15. Team Work Division

### Database and ORM Member

Responsible for models, database connection, initialization, reset, relationships, and constraints.

### CRUD Member

Responsible for CRUD operations, validations, commit, rollback, and error messages.

### Seed Data Member

Responsible for demonstration data, Indian patient data, camps, doctors, resources, staff, and alerts.

### Testing Member

Responsible for pytest tests, in-memory database setup, and verification.

### Streamlit Member

Responsible for dashboard, forms, tables, pages, and manual UI testing.

### Team Leader

Responsible for architecture, integration, GitHub, documentation, task division, testing coordination, and mentor presentation.

## 16. Run Commands

From Command Prompt:

```cmd
cd /d "C:\Users\DIVYANSHI\Desktop\infosys\Event Planning"
venv\Scripts\activate.bat
python -m database.reset_db --seed
```

When prompted, type:

```text
RESET
```

Run tests:

```cmd
python -m pytest -q
```

Run Streamlit:

```cmd
python -m streamlit run app.py
```

Open:

```text
http://localhost:8501
```

## 17. Future Scope

Future work includes:

- Smart token generation
- Waiting-time prediction
- Analytics dashboard with Plotly charts
- Emergency management Streamlit page
- Login and authentication
- Full consultation and admission UI
- Shared online database for multiple team members
- Optional FastAPI backend

## Conclusion

The project currently provides a complete database foundation, CRUD layer, seed dataset, automated tests, and Streamlit database integration for Medical Camp Management. The design is modular, explainable, and ready for future smart queue, analytics, authentication, and backend features.

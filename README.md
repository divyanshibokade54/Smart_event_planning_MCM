# Medical Camp Management Database

## Complete Project Report

The complete project report is available in [PROJECT_REPORT.md](PROJECT_REPORT.md).

Database-only foundation for the **Smart Event Planning Platform with Resource Coordination System**, focused on medical camp management.

## Database structure

- `users`: coordinators, doctors, volunteers, and administrators
- `locations`: places where camps are conducted
- `medical_camps`: camp schedule, capacity, and status
- `resources`: medicines, equipment, staff, and logistics inventory
- `resource_allocations`: resources assigned to a camp
- `patient_registrations`: patients registered for a camp

The SQLAlchemy ORM definitions are in `database/models.py`. The connection and session configuration are in `database/connection.py`.

## Initialize the database using Command Prompt

```cmd
venv\Scripts\activate
python -m database.init_db
python -m database.seed_data
```

This creates the local SQLite database file `medical_camp.db` and inserts sample medical-camp data. The backend and Streamlit frontend can be added after the database design is approved by your mentor.

## Phase 1A database schema

The SQLAlchemy model now defines 19 tables covering users, camps, patients, OPD/IPD registration, digital tokens, doctors, care, beds, resources, staff, and emergency alerts.

`python -m database.init_db` creates missing tables and prints the table list. It does not alter columns in an existing SQLite table. Because the existing local database contains the earlier six-table schema, it must be reset after confirming that the data is seed data only.

The reset command asks for the exact confirmation word `RESET`:

```cmd
python -m database.reset_db --seed
```

A backup is stored under `backups/` before schema changes. The backup folder is ignored by Git.

## Phase 1B: CRUD layer and seed data

The CRUD layer is implemented in the `crud/` package. It keeps database operations separate from the user interface and uses SQLAlchemy 2.0 `select()` statements.

Available CRUD modules:

- `crud/camps.py` — locations and medical camps
- `crud/patients.py` — patients and camp registrations
- `crud/doctors.py` — specializations, doctors, availability, and allocations
- `crud/resources.py` — resources, resource allocations, staff, and staff allocations
- `crud/emergency.py` — emergency alerts and notifications
- `crud/queue.py` — basic digital queue tokens
- `crud/care.py` — consultations, beds, and admissions

CRUD operations validate business rules such as camp capacity, duplicate registrations, available resource quantity, and occupied beds. Database constraint errors are rolled back and returned as readable `ValueError` messages.

`database/seed_data.py` creates repeatable demonstration data: 3 locations, 4 camps, 8 doctors, 40 patients, 60 registrations, tokens, consultations, beds, admissions, resources, staff, alerts, notifications, and users. Running the seed script again does not duplicate records.

CRUD tests are located in `tests/test_crud.py` and use an isolated in-memory SQLite database. The current test suite contains 6 passing tests.

## Phase 1C: Streamlit database connection

The Streamlit frontend now reads live data through the CRUD layer.

The home page displays:

- Total camps
- Patients registered
- OPD registrations
- IPD registrations
- Active doctors
- Resources below reorder level
- Open emergency alerts

Available Streamlit pages:

- `pages/1_Camps.py` — create, view, edit, and delete locations and camps
- `pages/2_Patient_Registration.py` — register OPD/IPD patients and manage registrations
- `pages/3_Doctors.py` — manage specializations, doctors, availability, and camp allocations
- `pages/4_Resources.py` — manage inventory, allocations, and low-stock resources

The shared helper in `utils/db_session.py` caches the SQLAlchemy engine with `st.cache_resource` and creates a fresh session for each page run. Streamlit pages do not contain raw SQL or ORM queries.

## Run the Streamlit application

After confirming that the local database contains only seed data, recreate and seed the current schema:

```powershell
.\venv\Scripts\Activate.ps1
python -m database.reset_db --seed
```

When prompted, type `RESET`. Then start Streamlit:

```powershell
python -m streamlit run app.py
```

Open `http://localhost:8501` in a browser.

Expected seeded dashboard values:

```text
Total Camps: 4
Patients Registered: 60
OPD: 50
IPD: 10
Doctors: 8
Low Stock: 2
Open Alerts: 1
```

## Manual Streamlit verification

1. Create, edit, and delete a camp from the Camps page.
2. Register both an outpatient and an inpatient and confirm the registration ID.
3. Add a specialization, doctor, availability record, and camp allocation.
4. Add a resource, verify low-stock highlighting, and allocate it to a camp.
5. Return to the home page and verify that the dashboard values reflect the database changes.

## Phase B1: Authentication and role-based access

Phase B1 adds a login boundary around the Streamlit application. Passwords are never stored as plain text; `services/auth_service.py` stores a random salt and a PBKDF2-HMAC-SHA256 hash in the form `salt$hash`.

The roles are `ADMIN`, `COORDINATOR`, `DOCTOR`, and `PATIENT`. The earlier `ATTENDEE` role is replaced by `PATIENT`; because this phase is recreating seed-only data, no old production rows need to be migrated. A patient account is linked to one row in `patients` through `patients.user_id`, and patient email is stored in `patients.email`.

The application now uses `st.navigation` and displays role-specific menus:

- Admin: dashboard, camps, patient registration, doctors, resources, and user management.
- Coordinator: dashboard, camps, and resources.
- Doctor: dashboard, live queue, and consultation workspace.
- Patient: dashboard, own profile, available camps, own registrations/tokens, and notifications.

Navigation hides pages, while `utils/auth_guard.py` also checks the role at the top of every view. Patient services check ownership before returning patient data. The old active pages were moved with `git mv` into `views/admin/`; the old `pages/` directory has no active Python pages (its stale ignored `__pycache__` is left untouched).

Demo accounts created by the seed script:

| Role | Email | Password |
| --- | --- | --- |
| Admin | `admin@medicalcamp.local` | `admin123` |
| Coordinator | `coordinator@medicalcamp.local` | `coord123` |
| Doctor | `doctor@medicalcamp.local` | `doctor123` |
| Patient | `patient@medicalcamp.local` | `patient123` |

Run the application after resetting the seed-only database:

```powershell
.\venv\Scripts\Activate.ps1
python -m database.reset_db --seed
python -m streamlit run app.py
```

The reset command requires the exact confirmation word `RESET`. The current B1 tests cover successful login, wrong-password failure, privileged-account protection, password change, and prevention of cross-patient profile access.

## Phase B2: Patient medical history and registration intake

B2 adds reusable patient history and camp-specific current-condition data:

- `patient_medical_history` stores one reusable history row per patient, including chronic conditions, allergies, medicines, surgeries, family history, and blood group.
- `registration_intake` stores current symptoms, duration, severity, vital-sign text, pregnancy status, emergency contact, and notification consent for one registration.
- Medical camps now have a `camp_type` and `target_city`.

The patient service validates patient age, camp capacity, duplicate registrations, and closed camps. It performs auto-triage before token creation: severity 5 or a red-flag phrase such as chest pain, breathing difficulty, unconscious, severe bleeding, or stroke produces `URGENT` priority. Patients aged 60 or above, or patients marked pregnant, produce `SENIOR` priority.

## Phase B3: Smart queue

B3 creates a per-camp token atomically with B2 registration. Queue order is emergency, urgent, senior, and normal, with normal patients aging into the next priority after the configurable wait limit. Active allocated doctors are assigned by shortest queue with camp-specialization preference. Doctors can call, complete, or skip patients; called patients past the configurable no-show limit are skipped automatically when the next patient is called.

Patients can use `My Token` to see status, expected call time, live estimated wait, camp time, and place. Doctors can use `Queue` for the live queue controls. Waiting-time estimates use completed consultation durations once a camp has at least ten completed consultations; otherwise they use configured doctor consultation times. B3 tests cover per-camp numbering, priority/aging, real-average wait prediction, duplicate protection, and no-show handling.

Patients can use `My Profile and History` to save reusable history, `Register for a Camp` to see camp details and submit current-condition intake, and `My Registrations` to review registration symptoms and severity.

B2 added tests for history reuse, intake persistence, urgent/senior triage, closed-camp rejection, invalid severity, and duplicate registration. The database must be backed up and reset before using this schema because SQLite `create_all()` does not alter existing tables.

## Phase B4: Emergency response coordination

B4 adds an emergency response workflow for alerts raised manually by an administrator or automatically by B2 patient triage:

- Alerts have `LOW`, `MEDIUM`, `HIGH`, or `CRITICAL` severity and move through `OPEN`, `ACKNOWLEDGED`, and `RESOLVED` statuses.
- When an alert is raised for a patient registration, its token is promoted according to the configured severity-to-queue-priority mapping.
- The service assigns an active doctor allocated to the camp. It prefers an available doctor with an emergency-matching specialization, then another available doctor with the shortest queue. If every allocated doctor is busy, it assigns the doctor with the shortest queue and records that the normal queue is paused. If no doctor is available, the alert is escalated to administrators and coordinators.
- B4 records a response log for alert creation, token promotion, doctor assignment, acknowledgement, resolution, and escalation. Admins and assigned doctors can review the timeline and act on alerts in their Emergency pages.
- In-app notifications are saved for active administrators and coordinators, the assigned doctor, and—when enabled for critical alerts—camp staff. Patient users can review their notifications. The notification delivery hook is currently a stub; email or external delivery is not implemented.
- The admin Emergency Coordination page shows active and total alert counts plus average acknowledgement and resolution times.

The emergency service is in `services/emergency_service.py`; the admin and doctor interfaces are `views/admin/6_Emergency.py` and `views/doctor/3_Emergency.py`. B4 behavior is covered by `tests/test_emergency_b4.py`, including doctor selection, escalation, critical-alert notifications, response metrics, and automatic critical alerts from triage.

As with earlier phases, back up and reset the seed-only database before using schema changes. SQLite `create_all()` creates missing tables but does not alter existing tables.

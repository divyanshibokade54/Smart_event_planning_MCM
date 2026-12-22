# Smart Event Planning Platform with Resource Coordination System

## Medical Camp Management System

A role-based medical camp management platform developed using Python, Streamlit, FastAPI, SQLAlchemy and SQLite.

The system supports administrators, coordinators, doctors and patients with modules for medical camp management, patient registration, smart queues, emergency coordination, resource management, analytics and user account administration.

---

## 1. Key Features

- Role-based authentication and access control.
- Medical camp creation and management.
- Patient registration and medical history management.
- Automatic patient triage and priority assignment.
- Smart queue and digital token management.
- Doctor allocation and consultation management.
- Emergency coordination and response tracking.
- Resource and inventory management.
- Admin analytics dashboard with charts and reports.
- User account creation and management through FastAPI REST APIs.
- Doctor profile and user account linking.
- Search, filter and account status management.
- Password reset functionality.

---

## 2. Technology Stack

| Component | Technology |
|---|---|
| Frontend | Streamlit |
| Backend API | FastAPI |
| Programming Language | Python |
| Database | SQLite |
| ORM | SQLAlchemy |
| API Validation | Pydantic |
| HTTP Client | Requests |
| Data Analysis | Pandas, NumPy |
| Visualization | Plotly |
| Authentication | PBKDF2-HMAC-SHA256 |
| Testing | Pytest |
| API Documentation | Swagger UI |

---

## 3. Project Structure

```text
Smart_event_planning_MCM/
|
+-- api/
|   +-- main.py
|
+-- crud/
|   +-- camps.py
|   +-- patients.py
|   +-- doctors.py
|   +-- resources.py
|   +-- emergency.py
|   +-- queue.py
|   +-- care.py
|
+-- database/
|   +-- models.py
|   +-- connection.py
|   +-- init_db.py
|   +-- seed_data.py
|
+-- services/
|   +-- auth_service.py
|   +-- analytics_service.py
|   +-- doctor_service.py
|   +-- emergency_service.py
|
+-- utils/
|   +-- api_client.py
|   +-- auth_guard.py
|   +-- db_session.py
|
+-- views/
|   +-- admin/
|   +-- doctor/
|   +-- patient/
|
+-- modules/
+-- tests/
+-- generated/
+-- app.py
+-- requirements.txt
+-- .env.example
+-- README.md
```

---

## 4. Installation and Setup

### Step 1: Clone the repository

```bash
git clone YOUR_REPOSITORY_URL
cd Smart_event_planning_MCM
```

Replace `YOUR_REPOSITORY_URL` with your repository URL.

### Step 2: Create a virtual environment

```bash
python -m venv .venv
```

### Step 3: Activate the virtual environment

For Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

### Step 4: Install dependencies

```bash
python -m pip install -r requirements.txt
```

### Step 5: Configure environment variables

```powershell
Copy-Item .env.example .env
```

Set four unique values for `DEMO_ADMIN_PASSWORD`, `DEMO_DOCTOR_PASSWORD`, `DEMO_COORDINATOR_PASSWORD`, and `DEMO_PATIENT_PASSWORD` in `.env` before running the seed script. Use at least eight characters for each. The seed script stores only salted password hashes.

Configure the database settings if required.

The default database is SQLite:

```text
medical_camp.db
```

The database URL can be overridden using `DATABASE_URL`.

### Step 6: Initialize the database

For a new database:

```bash
python -m database.init_db
python -m database.seed_data
```

The initialization command creates the database tables, and the seed command inserts demonstration data.

**Important:** Do not run `python -m database.reset_db --seed` on an existing database unless you have backed up the data and intentionally want to recreate it. The reset operation can remove existing records.

---

## 5. Running the Application

The application uses two services:

1. FastAPI backend.
2. Streamlit frontend.

Run them in separate terminals with the virtual environment activated.

### Terminal 1 - Start FastAPI Backend

```bash
python -m uvicorn api.main:app --reload
```

FastAPI base URL:

```text
http://127.0.0.1:8000
```

Interactive API documentation:

```text
http://127.0.0.1:8000/docs
```

### Terminal 2 - Start Streamlit Frontend

```bash
python -m streamlit run app.py
```

Open the application:

```text
http://localhost:8501
```

Keep both services running while using the integrated application.

---

## 6. Medical Camp Assistant LLM Providers

The Medical Camp Assistant has a local keyword fallback and can use multiple
OpenAI-compatible providers in sequential failover order. Configure the order in
`.env`:

```text
LLM_PROVIDER_ORDER=gemini,groq,none
```

The service tries providers from left to right, never sends the same request to
two providers simultaneously, and always keeps `none` as the final fallback.
A provider with a missing API key, model, or required endpoint is skipped. A
rate-limited provider is placed on a short configurable cooldown before it is
considered again.

| Provider | Required environment variables | Example endpoint |
|---|---|---|
| Gemini | `GEMINI_API_KEY`, `GEMINI_BASE_URL`, `GEMINI_MODEL`, optional `GEMINI_API_STYLE` | `https://generativelanguage.googleapis.com/v1beta/openai/` |
| Groq | `GROQ_API_KEY`, `GROQ_BASE_URL`, `GROQ_MODEL`, optional `GROQ_API_STYLE` | `https://api.groq.com/openai/v1` |
| OpenRouter | `OPENROUTER_API_KEY`, `OPENROUTER_BASE_URL`, `OPENROUTER_MODEL`, optional `OPENROUTER_API_STYLE` | `https://openrouter.ai/api/v1` |
| Ollama | `OLLAMA_BASE_URL`, `OLLAMA_MODEL`, optional `OLLAMA_API_STYLE` | `http://localhost:11434/v1` |
| OpenAI | `OPENAI_API_KEY`, `OPENAI_MODEL`, optional `OPENAI_API_STYLE` | OpenAI default endpoint |
| Local fallback | `none` in `LLM_PROVIDER_ORDER` | Existing keyword chatbot |

Model names are intentionally left for the provider's current documentation;
the application does not assume a model name. The provider that answers is
logged by name only. API keys remain server-side and must not be committed.

The assistant sends user messages and approved tool results only. It does not
send the whole database to a provider. Free provider tiers may use submitted
inputs according to their own terms, so use demo or seed data until the
provider's privacy and retention policy has been reviewed.

All providers use Chat Completions by default. Set `OPENAI_API_STYLE=responses`
to use the Responses API for OpenAI only; other providers always use Chat
Completions. `LLM_HISTORY_TURNS` controls how many prior user/assistant turns
are sent with each request. Run `python -m chatbot.check_llm` to test provider
connectivity and tool calling without sending patient data.

It exposes only narrow, read-only, role-aware tools for camps, registrations,
tokens, notifications, queues, resources, dashboards, alerts, and help content.
Emergency phrases are handled by fixed application guidance before any provider
call.

---

## 7. FastAPI REST API - User Management

The project includes a FastAPI backend that provides REST API endpoints for user account management.

The Streamlit Admin User Management page communicates with the FastAPI backend through:

```text
utils/api_client.py
```

The API communicates with the same SQLite database used by the Streamlit application.

### Available API Endpoints

| HTTP Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Check API status |
| POST | `/users` | Create a user account |
| GET | `/users` | Retrieve all user accounts |
| PUT | `/users/{user_id}` | Replace user details |
| PATCH | `/users/{user_id}` | Partially update user details |
| PATCH | `/users/{user_id}/password` | Reset user password |
| DELETE | `/users/{user_id}` | Delete a user account |

### API Integration Architecture

```text
              Streamlit Frontend
                      |
                      v
             Admin User Management
                      |
                      v
                api_client.py
                      |
                 HTTP Requests
                      |
                      v
               FastAPI Backend
                      |
                      v
                  api/main.py
                      |
                      v
             Authentication Services
                      |
                      v
               SQLAlchemy ORM
                      |
                      v
                SQLite Database
                medical_camp.db
```

### Integrated User Management Features

- Retrieve all user accounts through the GET API.
- Create administrator, coordinator and doctor accounts through the POST API.
- Replace user details through the PUT API.
- Update account information and status through the PATCH API.
- Reset passwords through the password-reset API.
- Delete accounts through the DELETE API.
- Search and filter user accounts in the Streamlit interface.
- Link doctor profiles to doctor user accounts using the existing doctor service.

### API Testing

FastAPI provides interactive Swagger documentation.

Open:

```text
http://127.0.0.1:8000/docs
```

Use Swagger UI to inspect the available endpoints, provide request data and view API responses.

**Security note:** The current user-management API endpoints do not independently enforce authentication and authorization. This implementation is intended for local development and testing. Add API authentication and authorization before exposing the backend publicly.

---

## 8. User Roles and Demo Credentials

The application supports four user roles.

| Role | Demo username |
|---|---|
| Administrator | `admin@medicalcamp.local` |
| Coordinator | `coordinator@medicalcamp.local` |
| Doctor | `doctor@medicalcamp.local` |
| Patient | `patient@medicalcamp.local` |

Demo passwords are chosen locally through the environment variables above. The login page never displays them.

### Role Permissions

| Role | Main Permissions |
|---|---|
| Admin | Analytics dashboard, camps, patients, doctors, resources, users, emergencies and settings |
| Coordinator | Camps, locations, resources and operational coordination |
| Doctor | Assigned queue, consultations, patient details and emergency response |
| Patient | Profile/history, camp registration, tokens and notifications |

---

## 9. Database Structure

The project uses SQLAlchemy ORM for database operations.

Important database entities include:

- `users`: User accounts and roles.
- `patients`: Patient information.
- `doctors`: Doctor profiles and specializations.
- `locations`: Medical camp locations.
- `medical_camps`: Camp schedules, capacity and status.
- `patient_registrations`: Patient registrations.
- `registration_intake`: Patient symptoms and current medical information.
- `patient_medical_history`: Reusable patient medical history.
- `tokens`: Digital queue tokens.
- `doctor_allocations`: Doctor assignments.
- `resources`: Medicines and equipment.
- `resource_allocations`: Resources assigned to camps.
- `beds`: Available camp beds.
- `admissions`: Patient admission records.
- `emergency_alerts`: Emergency alerts and their status.
- `alert_notifications`: Emergency notification records.

The SQLAlchemy models are defined in:

```text
database/models.py
```

Database connection and session configuration:

```text
database/connection.py
```

---

## 10. Authentication and Role-Based Access

The authentication module is implemented in:

```text
services/auth_service.py
```

The system supports:

- Password hashing using PBKDF2-HMAC-SHA256.
- User login and authentication.
- Password change and reset.
- Account activation and deactivation.
- Role-based page access.
- Patient ownership validation.

The supported roles are:

```text
ADMIN
COORDINATOR
DOCTOR
PATIENT
```

The application uses Streamlit navigation and role checks through:

```text
utils/auth_guard.py
```

---

## 11. Patient Registration and Automatic Triage

The patient registration module supports:

- Patient personal information.
- Reusable medical history.
- Chronic conditions and allergies.
- Current symptoms and symptom duration.
- Severity assessment.
- Vital-sign information.
- Emergency contact details.
- Notification consent.

The registration service validates patient age, camp capacity, duplicate registrations and camp status.

### Automatic Triage

The system assigns priority based on patient intake information.

- Severity 5 or specified red-flag symptoms produce `URGENT` priority.
- Patients aged 60 or above, or patients marked pregnant, receive `SENIOR` priority.
- Other patients receive the appropriate normal priority.

This helps medical staff prioritize patients requiring faster attention.

---

## 12. Smart Queue and Digital Token Management

The smart queue module provides:

- Automatic token generation.
- Per-camp token numbering.
- Emergency and urgent patient prioritization.
- Senior and normal patient queues.
- Priority aging based on waiting time.
- Doctor allocation based on queue workload.
- Consultation status tracking.
- Estimated waiting-time calculation.

Doctors can call, complete or skip patients through the queue interface.

Patients can view their token status and estimated waiting time through their dashboard.

---

## 13. Emergency Coordination and Response Tracking

The emergency management module supports emergency alerts raised manually or through automatic patient triage.

### Emergency Severity Levels

- LOW
- MEDIUM
- HIGH
- CRITICAL

### Emergency Status

- OPEN
- ACKNOWLEDGED
- RESOLVED

### Main Features

- Raise emergency alerts.
- Assign available doctors.
- Promote patient queue priority.
- Acknowledge emergency alerts.
- Resolve emergencies.
- Track emergency response history.
- Escalate alerts when no doctor is available.
- Generate in-app notifications for relevant users.
- Display emergency metrics in the administrator dashboard.

The emergency service is implemented in:

```text
services/emergency_service.py
```

Admin and doctor interfaces:

```text
views/admin/6_Emergency.py
views/doctor/3_Emergency.py
```

The notification delivery hook currently supports persisted in-app notifications; external email delivery is not implemented.

---

## 14. Resource Management

The resource management module supports:

- Resource registration.
- Inventory tracking.
- Resource allocation to medical camps.
- Available quantity monitoring.
- Reorder-level warnings.
- Resource consumption tracking.
- Expiry-date monitoring.

Administrators and coordinators can manage resources through their respective interfaces.

---

## 15. Analytics and Administrator Dashboard - B7

The B7 release adds a read-only analytics service:

```text
services/analytics_service.py
```

The dedicated administrator dashboard is located at:

```text
views/admin/dashboard.py
```

### Dashboard Features

- KPI cards.
- OPD/IPD registration charts.
- Doctor utilization.
- Resource consumption.
- Registrations over time.
- Camp capacity utilization.
- Live emergency information.
- Queue health.
- Idle-doctor warnings.
- Bed occupancy.
- Low-stock and expiry warnings.
- Camp filtering.
- CSV downloads.

Expensive analytics queries are cached in Streamlit for 30 seconds.

B7 does not add database tables; it reads the existing schema.

---

## 16. Notification Events

| Event | Trigger | Recipients/Channel |
|---|---|---|
| Patient registration | Patient registration and token creation | Patient in-app notification; email hook |
| Urgent/emergency triage | High-severity intake or emergency alert | Assigned doctor, administrators and coordinators |
| Doctor allocation | Doctor assigned to a camp or emergency | Doctor and coordination team |
| Low stock | Allocation reaches or falls below reorder level | Administrator/coordinator notification hook |
| Expiry warning | Resource expires within 30 days | Administrator/coordinator dashboard warning |
| Camp cancellation/time change | Camp schedule changes | Registered patients through notification hook |

---

## 17. Automated Testing

The project uses Pytest for automated testing.

Run the complete test suite:

```bash
python -m pytest -q
```

Check installed dependency compatibility:

```bash
python -m pip check
```

### Latest Verified Test Result

```text
41 passed in 5.82s
```

The test suite passed after the FastAPI user-management integration.

---

## 18. Manual Application Verification

The following workflows can be used to verify the application:

1. Log in using the administrator account.
2. Create, view and manage medical camps.
3. Register patients and verify registration details.
4. Check automatic triage and token generation.
5. Verify doctor allocation and queue management.
6. Test emergency alert creation and response tracking.
7. Add resources and verify inventory updates.
8. Open the analytics dashboard and inspect the charts.
9. Open Admin User Management and retrieve user accounts through FastAPI.
10. Create a test staff account through the API.
11. Activate and deactivate the test account.
12. Reset the test account password.
13. Verify doctor profile linking.

---

## 19. Five-Minute Project Demonstration

A suggested demonstration sequence:

1. Log in as the demo patient and open Available Camps.
2. Open or update the patient profile history.
3. Select a camp and submit the registration intake.
4. Show the generated registration ID and queue token.
5. Submit an urgent symptom such as chest pain or breathing difficulty to demonstrate automatic triage.
6. Log in as a doctor and show the assigned queue and emergency notification.
7. Log in as an administrator and open the Analytics Dashboard.
8. Demonstrate the KPI cards, emergency panel, queue health and camp performance.
9. Open User Management and demonstrate account creation, status management and password reset through FastAPI.
10. Show the Swagger API documentation at `/docs`.

---

## 20. Analytics Database Relationships

```mermaid
erDiagram
    USERS ||--o| PATIENTS : owns
    USERS ||--o{ DOCTORS : links
    LOCATIONS ||--o{ MEDICAL_CAMPS : hosts
    MEDICAL_CAMPS ||--o{ PATIENT_REGISTRATIONS : receives
    PATIENTS ||--o{ PATIENT_REGISTRATIONS : makes
    PATIENT_REGISTRATIONS ||--o| REGISTRATION_INTAKE : has
    PATIENT_REGISTRATIONS ||--o| TOKENS : receives
    MEDICAL_CAMPS ||--o{ DOCTOR_ALLOCATIONS : assigns
    DOCTORS ||--o{ DOCTOR_ALLOCATIONS : works
    MEDICAL_CAMPS ||--o{ RESOURCE_ALLOCATIONS : consumes
    RESOURCES ||--o{ RESOURCE_ALLOCATIONS : supplies
    MEDICAL_CAMPS ||--o{ BEDS : provides
    BEDS ||--o{ ADMISSIONS : used_by
    MEDICAL_CAMPS ||--o{ EMERGENCY_ALERTS : raises
    EMERGENCY_ALERTS ||--o{ ALERT_NOTIFICATIONS : creates
```

---

## 21. Complete Project Report

The complete project report is available in:

[PROJECT_REPORT.md](PROJECT_REPORT.md)

---

## Project Summary

The Smart Event Planning Platform with Resource Coordination System - Medical Camp Management System provides an integrated solution for medical camp operations.

It combines Streamlit-based user interfaces, FastAPI REST APIs, SQLAlchemy database operations and role-based access control to support patient registration, medical camp coordination, smart queue management, emergency response, resource tracking and analytics.

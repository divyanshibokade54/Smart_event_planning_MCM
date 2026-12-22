# Complete Project Report

## Smart Event Planning Platform with Resource Coordination System
### Application: Medical Camp Management System

**Programme:** Infosys Springboard Virtual Internship 7.0  
**Report coverage:** Project history through 20 December 2026  
**Prepared from:** Current source tree, project documentation, and available Git history

---

## Abstract

The Smart Event Planning Platform with Resource Coordination System is the broader internship project. The application developed by the team is a Medical Camp Management System. It brings camp planning, patient accounts, registrations, triage, doctor coordination, queue management, consultations, resources, emergencies, analytics, and user support into one role-based application.

The project began with a relational database and a small set of Streamlit pages. It grew through successive milestones into a layered Python application. Streamlit provides the user interface; service modules contain application workflows; CRUD modules handle reusable database operations; SQLAlchemy maps Python objects to a SQLite database; and a FastAPI service provides user-account endpoints. The application currently defines 23 database tables. The latest feature added to the repository is the Medical Camp Assistant, which can use configured OpenAI-compatible language-model providers and a local knowledge-based fallback. Its database tools are read-only and filtered by the signed-in role.

This report combines the development stages recorded in the repository with the present implementation. It describes the technologies, architecture, database, complete user workflows, validation rules, project timeline, verification approach, operating steps, and known limitations. Feature descriptions refer to code present in the project; provider access and live deployment depend on local configuration and have not been independently confirmed by this report.

## 1. Introduction

Medical camps involve several connected activities: selecting locations and dates, estimating capacity, registering patients, collecting health information, assigning clinicians and resources, managing the patient queue, recording consultations, and responding to urgent incidents. If these activities are tracked in separate spreadsheets or paper registers, staff can have difficulty finding current information and coordinating work.

The project addresses this coordination problem by keeping core records in a shared relational database and exposing role-specific workflows through a browser-based interface. The system is designed for four main roles: administrator, coordinator, doctor, and patient. Public visitors can also view public information and use the public assistant surface.

The platform name describes the broader internship project. The implemented application domain is medical camp operations. The project is a development and demonstration system, not a replacement for professional clinical judgement or a production hospital record system.

### 1.1 Problem statement

Medical-camp operations require reliable links among people, camps, registrations, doctors, supplies, queue tokens, and emergency actions. Disconnected records can cause duplicate registrations, unclear responsibilities, slow queue coordination, poor stock visibility, and incomplete emergency histories. The project provides one modular application and database for organizing these connected tasks.

### 1.2 Objectives

- Store camps, locations, users, patients, doctors, staff, resources, and care records in a structured relational database.
- Give users a login and limit application pages according to their role.
- Let patients manage their profile and reusable medical history.
- Capture current symptoms and intake information for each camp registration.
- Apply configurable rule-based triage and issue a digital queue token.
- Help doctors process patients through a priority-aware queue and record consultation outcomes.
- Coordinate staff, doctors, supplies, beds, and camp assignments.
- Track emergencies, notifications, acknowledgement, resolution, and response history.
- Show administrators operational and historical summaries through dashboards.
- Provide an assistant for application information and selected role-authorized read-only data queries.

## 2. Project development history

The available repository history begins on **16 November 2026**. Git records the most recent project commits on **19 December 2026**. The report date is 20 December 2026.

| Period | Stage | Work recorded in the project |
|---|---|---|
| 16–17 November | Repository and database start | Initial repository setup and the first medical-camp database structure. |
| 19 November | Milestone 1 foundation | Expanded SQLAlchemy schema, SQLite foreign-key enforcement, CRUD modules, repeatable seed data, initial tests, and Streamlit-to-database integration. |
| 26–27 November | B1 and B2 | Authentication and role-aware views; patient medical history and camp-specific intake; registration validations and triage workflow. |
| 27–29 November | B3 and B4 | Queue and emergency modules; smart token workflow, priority ordering, emergency alert lifecycle, response logs, and related notifications. |
| 30 November | Interface integration | Medical-camp UI and dashboard redesign. |
| 9 December | B6 resource and allocation work | Camp distribution support, resource management, staff and doctor allocation, and allocation validation. |
| 10 December | B7 analytics | Administrator analytics dashboard and read-only operational analytics. |
| 14 December | Consultation, live queue, and API | Doctor-account linking, consultation workflow, live queue monitoring, and FastAPI integration for user management. |
| 17–18 December | Application interface work | Updated application UI, login flow, patient registration screen, and project documentation. |
| 19 December | Medical Camp Assistant | Assistant service and UI integration, local knowledge content, role-filtered read-only tools, provider failover configuration, and fallback behavior. |
| 20 December | Report snapshot | This report consolidates the implementation available in the working project tree. |

The older milestone reference described some queue and wait-time capabilities as future work. The current source includes automatic token numbering, configured priority order and priority aging, doctor selection, queue state transitions, and wait-time prediction. This report describes the current source rather than carrying forward those older pending-status statements.

## 3. Technology stack and development environment

### 3.1 Main technologies

| Technology | Project use |
|---|---|
| Python | Application code, service workflows, validation, data access, and integrations. |
| Streamlit | Browser-based interface, forms, role-specific navigation, tables, dashboards, and chat surfaces. |
| FastAPI | REST endpoints for user account management. |
| Uvicorn | ASGI server used to run the FastAPI application. |
| SQLAlchemy 2.x | ORM models, relationships, query construction, sessions, and transactions. |
| SQLite | Local relational database stored by default in `medical_camp.db`. `DATABASE_URL` can select another SQLAlchemy database URL. |
| Pydantic | FastAPI request validation and typed API payloads. |
| Pandas | Tabular data preparation and CSV downloads for operational views and analytics. |
| Plotly | Interactive charts in the administrator analytics dashboard. |
| Requests | HTTP client used by the Streamlit user-management page to call FastAPI. |
| OpenAI Python SDK | Provider-neutral client used to connect to supported OpenAI-compatible LLM endpoints. |
| python-dotenv | Loads environment-based configuration in selected application and diagnostic modules. |
| Pytest | Automated tests for database, service, access-control, API, queue, emergency, and assistant behavior. |
| Git | Version history and collaboration record. |

The dependency file also declares Altair, NumPy, bcrypt, qrcode, Pillow, ReportLab, and email-validator. The current password implementation uses Python's `hashlib.pbkdf2_hmac` and `hmac.compare_digest`; bcrypt is not the hashing method used by the authentication service. The presence of a dependency in `requirements.txt` alone does not mean it is part of every active workflow.

### 3.2 Authentication and application settings

Passwords are stored as salted PBKDF2-HMAC-SHA256 hashes using 200,000 iterations. Authentication normalizes email addresses, checks account activation, and compares password hashes using a constant-time comparison. Application rules such as queue priority order, queue aging, triage thresholds, and selected notification settings are stored in the `app_settings` table and accessed through the settings service. Environment variables can override selected settings and hold provider credentials. A settings view exists under `views/admin/`, but it is not currently added to the administrator page list in `app.py`.

## 4. System architecture

The application separates the user interface, business workflows, database operations, and persistence. This makes the user-facing files smaller and allows services to apply common rules across multiple screens.

```text
Browser
  |
  +--> Streamlit app and role-based pages
  |       +--> Domain services --> CRUD --> SQLAlchemy --> SQLite
  |       +--> Assistant service --> role-checked read-only tools --+
  |                                    +--> Optional LLM providers   |
  |                                    +--> Local knowledge fallback|
  |                                                                 |
  +--> Admin user page --> HTTP client --> FastAPI --> SQLAlchemy --+
                                              Same project database
```

### 4.1 Layer responsibilities

| Layer | Responsibility | Examples |
|---|---|---|
| Presentation | Collect user input and display results. | `app.py`, `home.py`, `pages/`, `views/` |
| Navigation and access | Build role-specific navigation and stop unauthorized page access. | `utils/auth_guard.py`, `utils/auth_navigation.py` |
| Service | Implement application rules and multi-step workflows. | `services/patient_service.py`, `queue_service.py`, `emergency_service.py` |
| CRUD | Provide reusable create, read, update, and delete operations. | `crud/patients.py`, `crud/queue.py`, `crud/resources.py` |
| Database | Define records, links, constraints, sessions, and SQLite persistence. | `database/models.py`, `database/connection.py` |
| REST API | Validate and process account-management HTTP requests. | `api/main.py`, called through `utils/api_client.py` |
| Assistant integration | Apply role access, validate tool requests, call configured providers, and provide fallback answers. | `services/llm_assistant_service.py`, `chatbot/` |

### 4.2 Database session and transaction flow

The database connection module creates the SQLAlchemy engine and session factory. SQLite connections enable foreign-key enforcement with `PRAGMA foreign_keys=ON`. Streamlit views obtain a session through `utils/db_session.py`; FastAPI receives a session through the `get_db` dependency. Services and CRUD functions query the ORM models, commit successful writes, and roll back failed writes. Multi-record registration uses one transaction so a failed token or emergency step does not leave a partial registration.

## 5. Application navigation and user roles

The main Streamlit entry point initializes the database, resolves public login/registration routes, builds navigation for the logged-in role, and renders the shared assistant widget when appropriate. Login identity is kept in Streamlit session state, including user ID, role, name, and linked patient ID where applicable. Logout clears login information and the current assistant conversation.

| Role | Main pages and capabilities |
|---|---|
| Public | Public home, login, patient registration entry point, and public assistant information. |
| Patient | Medical Camp Assistant, profile and medical history, available camps, own registrations and token, and own notifications. |
| Doctor | Medical Camp Assistant, assigned queue, consultation workspace, and emergency response page. |
| Coordinator | Medical Camp Assistant, camps, resources, and live queue oversight. |
| Administrator | Medical Camp Assistant, analytics dashboard, camps, patient registration, doctors, resources, live queue, user management, emergencies, and settings. |

Page guards check the logged-in state and permitted role. Patient services also compare the requested patient ID with the ID derived from the signed-in session before returning patient-specific data.

## 6. Database design

The SQLAlchemy model definitions in `database/models.py` currently declare **23 tables**. The database stores linked records rather than putting unrelated operational information in one large table.

### 6.1 Table catalogue

| Domain | Tables | Purpose |
|---|---|---|
| Accounts and configuration | `users`, `app_settings` | Login identity, role, activation state, and administrator-managed rules. |
| Camps and places | `locations`, `medical_camps` | Camp venue, date/time, type, target city, capacity, status, and creator. |
| Patient records | `patients`, `patient_medical_history`, `patient_registrations`, `registration_intake` | Patient profile, reusable history, camp-specific registration, and current visit intake. |
| Queue and care | `tokens`, `consultations`, `beds`, `admissions` | Digital queue, care notes, inpatient bed inventory, and admission/discharge records. |
| Doctors | `specializations`, `doctors`, `doctor_availability`, `doctor_allocations` | Doctor profiles, specialty, availability, and camp assignment. |
| Resources and staff | `resources`, `resource_allocations`, `staff`, `staff_allocations` | Inventory, camp-level allocation, support staff, and staff assignment. |
| Emergency response | `emergency_alerts`, `emergency_response_log`, `alert_notifications` | Alert severity/status, response audit entries, and persisted in-app recipients. |

### 6.2 Key relationships

```text
Location 1 ---- many Medical Camps
Medical Camp 1 ---- many Patient Registrations ---- 1 Patient
Patient 1 ---- 0 or 1 Patient Medical History
Patient Registration 1 ---- 0 or 1 Registration Intake
Patient Registration 1 ---- 0 or 1 Token
Medical Camp 1 ---- many Doctor Allocations ---- 1 Doctor
Patient Registration 1 ---- many Consultations ---- 1 Doctor
Medical Camp 1 ---- many Beds ---- many Admissions
Medical Camp 1 ---- many Resource Allocations ---- 1 Resource
Medical Camp 1 ---- many Staff Allocations ---- 1 Staff
Medical Camp 1 ---- many Emergency Alerts ---- many Response Logs / Notifications
```

### 6.3 Important data-integrity rules

- User email and specialization name are unique.
- The same patient cannot be registered twice for the same camp.
- A registration can have at most one token; token numbers are unique within a camp.
- Camp capacity must be positive; patient age is constrained to 0–120 when supplied.
- Intake severity is 1–5 and symptom duration cannot be negative.
- Resource quantity cannot be negative; each resource allocation must have a positive quantity.
- Doctor and staff allocations are unique per camp and person.
- Bed numbers are unique within each camp.
- Foreign keys connect records and SQLite foreign-key checks are enabled for each connection.

### 6.4 Database setup and current schema note

The default SQLite file is `medical_camp.db` in the project directory. The database URL is configured in `config.py` and can be overridden by `DATABASE_URL`. `database/init_db.py` imports the ORM models and calls SQLAlchemy `create_all`; `database/seed_data.py` inserts demonstration data. Seed values are meant for development and presentation and should not be treated as live clinical records.

The current model metadata contains 23 tables. The separate `EXPECTED_TABLES` checklist in `database/init_db.py` currently names 21 and omits `patient_medical_history` and `registration_intake`. `create_all` still sees imported model metadata, but the script's final missing-table check will not report those two if absent. Existing SQLite tables are not altered by `create_all`; a schema change to an existing database requires a migration or a deliberate, backed-up rebuild.

## 7. Main application workflows

### 7.1 Login and patient account creation

Patients can create an account through the public registration flow. The authentication service normalizes the email, validates account rules, hashes the password, and creates or links a patient profile. Administrator account operations can create staff-role accounts. Login returns only active accounts with a matching password. Role-specific page navigation is assembled after authentication.

### 7.2 Camp planning and distribution

Administrators create locations and medical camps with a camp type, schedule, capacity, location, target city, and lifecycle status. Camp pages provide create, view, update, and deletion operations subject to database rules. Camp distribution logic can suggest suitable existing camps using location/city, camp type, capacity, and date-related criteria. Doctor, staff, and resource assignments connect operational capacity to a camp.

### 7.3 Patient profile, history, and registration

The patient profile holds contact and demographic information. A separate one-to-one medical-history record can store chronic conditions, allergies, current medicines, surgeries, family history, and blood group. This reusable history is distinct from visit-specific intake.

For a camp visit, the registration records the camp, patient, OPD/IPD type, status, and timestamp. Its intake records current symptoms, symptom duration, severity, temperature, blood pressure, pregnancy status, emergency contact, and notification consent. The service rejects duplicate registrations, closed or completed camps, invalid severity/duration, invalid age, and registrations beyond camp capacity.

### 7.4 Rule-based triage and automatic token creation

The triage service reads administrator-managed settings. It evaluates configured symptom keywords and severity mappings first. The current default settings map severity 5 to `URGENT`; configured red-flag keywords can map to `URGENT` or `EMERGENCY`. If no higher rule matches, a patient meeting the configured senior age threshold or pregnancy rule receives `SENIOR`; otherwise the token gets the configured normal priority.

The registration service creates the registration and intake, flushes them, generates a sequential token number within the camp, and commits the grouped operation once. If the calculated priority is in the configured automatic-alert set, it can also create an emergency alert in the same transaction. Failed validation or write operations roll back the transaction.

### 7.5 Smart queue and doctor workflow

Queue priority is configurable. The default order is `EMERGENCY`, `URGENT`, `SENIOR`, then `NORMAL`; token number breaks ties within a priority. Waiting normal-priority tokens can age to the next priority after the configured time threshold. A token stores status and issued/called/expected/completed timestamps.

Doctor allocation considers active doctors assigned to the camp. The assignment service prefers a specialty matching the camp type and then the doctor with the shortest active queue. A doctor can call the next token, complete the active token, or skip a waiting/called token. The system prevents a doctor from calling a second patient while one is in consultation and can mark overdue called patients as no-shows. Completing the token updates the registration status.

The patient token view and assistant can provide queue status and a predicted wait. The estimate uses queue position, the average completed consultation time once enough samples exist, or configured doctor averages before that, divided by the number of active allocated doctors. It is an operational estimate and can change as the queue changes.

### 7.6 Consultations, inpatient admissions, and discharge

The doctor consultation workspace is restricted to the doctor's linked profile and assigned camp queue. It can record diagnosis, prescription, notes, and consultation start/end times. For an inpatient registration, the doctor can select a free bed, admit the patient with notes, and record discharge. Database and care-service checks prevent an occupied bed from being assigned again.

### 7.7 Resources and staff

Resources are categorized as medicine, equipment, staff, or logistics. Each resource has available quantity, unit, reorder level, and optional expiry date. Allocation records connect a quantity to a camp and update stock while preventing negative inventory. Resource pages expose available/allocated stock, low-stock warnings, and expiry information. Staff records capture a support worker and role title; staff allocations assign them to camps.

### 7.8 Emergency coordination

The emergency service supports manual alert creation and configured triage triggers. Alerts carry a camp, optional registration, severity (`LOW`, `MEDIUM`, `HIGH`, or `CRITICAL`), description, timestamps, and status (`OPEN`, `ACKNOWLEDGED`, `RESOLVED`). The service prefers a free doctor allocated to the camp, first matching the emergency/camp specialty and then using queue length. If every allocated doctor is busy, it can choose the doctor with the shortest queue and record that normal queue work should pause. If no doctor is allocated, the alert is escalated to administrators/coordinators.

Emergency handling can promote the linked token, persist in-app notifications, and append actions to `emergency_response_log`. The workflow records acknowledgement and resolution times used by the analytics dashboard. Email/SMS delivery is not implemented; notification persistence and application display are in-app. Admin and doctor emergency view files exist, but the current `_pages_for_role` function does not register them in the main navigation. Automatic triage and the emergency service are implemented, while a directly reachable manual acknowledge/resolve screen is not currently exposed through the standard menu.

### 7.9 Administrator analytics and live queue

The B7 analytics service reads existing data and provides patient/OPD/IPD totals, age and gender distributions, doctor utilization, resource allocation/consumption, camp performance, registrations over time, bed occupancy, queue health, emergency response time, and active alerts. The administrator dashboard uses Pandas and Plotly for tables, CSV downloads, and visualizations. Camp filtering narrows the displayed data.

The live queue view shows waiting and in-consultation tokens and doctor workload. It can identify an idle allocated doctor while patients are waiting. Analytics do not add separate tables; they summarize existing operational records.

### 7.10 User-management REST API

The FastAPI application is in `api/main.py`. The Streamlit admin page calls it through `utils/api_client.py`. The API and the Streamlit application use the same configured SQLAlchemy database.

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/` | API health/message endpoint. |
| `POST` | `/users` | Create a user account. |
| `GET` | `/users` | List user records without password hashes. |
| `PUT` | `/users/{user_id}` | Replace editable user fields. |
| `PATCH` | `/users/{user_id}` | Partially update account fields. |
| `PATCH` | `/users/{user_id}/password` | Reset an account password through the authentication service. |
| `DELETE` | `/users/{user_id}` | Delete a user record. |

Pydantic validates request fields and FastAPI exposes interactive Swagger documentation at `/docs` when the local API is running. The current API routes do not enforce authentication or authorization themselves. The admin-only Streamlit page is a UI boundary; it does not secure direct API requests. The API must not be exposed publicly until server-side authentication and authorization are added.

### 7.11 Medical Camp Assistant

The assistant is available as a role-aware page and a floating widget. It shares conversation history within the current Streamlit session. Its service can use Gemini, Groq, OpenRouter, Ollama, or OpenAI-compatible providers in a configured sequential order. Providers are tried one at a time; missing credentials/configuration are skipped, rate limits can trigger a cooldown, and a local keyword/knowledge response is the final fallback. Message size, per-session request rate, history length, timeout, output size, and number of tool-call rounds are configurable limits.

The service classifies the signed-in identity, limits provider history and message size, validates tool names and arguments, and filters tools by role. Read-only tools cover public camp information, doctor allocation, help content, and selected role-specific views such as a patient's own registration/token/notifications, a doctor's queue, or staff dashboard and emergency summaries. Patient identity is taken from the authenticated session, so the model cannot request another patient by supplying an ID. Tool results supply database facts instead of asking the model to invent them. Emergency phrases use fixed application guidance before a model call; the assistant does not diagnose or prescribe.

The whole database is not sent to a provider. A submitted user message and configured recent chat turns may be sent to the selected external provider, and approved tool results can be returned to it. Provider credentials remain in environment configuration and should never be committed. Remote provider success depends on credentials, endpoint/model configuration, network access, and provider availability. The latest assistant status note recorded provider errors and did not confirm a successful live tool call after the most recent request-shape adjustment.

## 8. Project structure

```text
Smart_Event_Planning_MCM/
|-- api/                 FastAPI user-management service
|-- chatbot/             Assistant UI, provider diagnostics, and knowledge files
|-- crud/                Database create/read/update/delete modules
|-- database/            ORM models, connection, initialization, seed, settings
|-- modules/             Shared application-facing management functions
|-- pages/               Public login, registration, and home screens
|-- services/            Authentication and business workflows
|-- tests/               Pytest coverage for project behavior
|-- utils/               Sessions, access guards, navigation, and API client
|-- views/admin/         Admin and coordinator operational pages
|-- views/doctor/        Doctor queue, consultation, and emergency pages
|-- views/patient/       Patient profile, camp, registration, and notification pages
|-- app.py               Streamlit entry point and role navigation
|-- config.py            Database URL configuration
|-- requirements.txt     Python package dependencies
|-- .env.example         Safe configuration template
|-- README.md            Setup and feature documentation
```

## 9. Testing and verification

Tests are organized under `tests/` and use a fresh SQLite database fixture so that test operations do not depend on the normal project database. The test modules cover:

- CRUD operations, duplicate registration, capacity limits, resource stock, and bed occupancy.
- Login, password validation, role restrictions, patient ownership, and navigation routes.
- Patient history, intake, triage, registration atomicity, and automatic token creation.
- Sequential token numbering, priority ordering/aging, waiting-time estimation, no-shows, and doctor assignment.
- Consultation, completion, admission, discharge, and doctor ownership.
- Camp distribution, staff/doctor allocation, resource handling, and administrator analytics.
- Emergency allocation, escalation, notifications, alert lifecycle, and response metrics.
- Assistant provider configuration, tool validation, role access, failover, fallback, and answer quality with mocked providers.

The latest result recorded in the existing assistant status report is **66 passed in 10.98 seconds**. This result is quoted from the project note and was not rerun while preparing this report. A fresh verification should be performed before using the number in a final submission. The test suite mocks provider calls; passing local tests does not prove a remote LLM provider is currently reachable.

## 10. Setup and run instructions

Use the following commands from the project root in PowerShell. Create and activate a virtual environment, install the dependencies, and copy `.env.example` to `.env`. Set unique development passwords and provider settings locally; do not include `.env` values in a submitted report or source control.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -m database.init_db
python -m database.seed_data
```

Run the backend and frontend in separate terminals:

```powershell
# Terminal 1: FastAPI
python -m uvicorn api.main:app --reload

# Terminal 2: Streamlit
python -m streamlit run app.py
```

The Streamlit application opens at `http://localhost:8501`. The API is served at `http://127.0.0.1:8000`; interactive API docs are at `http://127.0.0.1:8000/docs`. Do not run the database reset command against an existing database unless the intention is to discard and rebuild its data after making a backup.

## 11. Current limitations and next steps

1. **API authorization:** Add authentication and role authorization to FastAPI routes before deploying beyond a trusted local development environment.
2. **Database migration:** Replace reliance on `create_all` for evolving existing schemas with a versioned migration process, and make the expected-table check include all 23 models.
3. **Notification delivery:** Add and verify an approved email/SMS provider if external delivery is required. Current notifications are persisted in-app.
4. **Navigation completeness:** Add the existing admin and doctor emergency views and the admin settings view to role navigation, then verify that each page enforces its intended role.
5. **LLM live verification:** Run `python -m chatbot.check_llm` in the intended runtime network and confirm both normal completion and tool-calling for configured providers. Review each provider's data handling and retention terms before sending personal information.
6. **Clinical governance:** Have qualified medical stakeholders review triage and emergency rules before any real-world use. The implemented rules are configurable software prioritization rules, not a validated medical decision system.
7. **Production deployment:** Select a managed database and deployment strategy, configure backups, secrets, monitoring, and secure transport before multi-user public operation.
8. **Interface polish:** Complete cross-browser, mobile-width, and accessibility checks for all user roles and the assistant widget.
9. **Data and privacy operations:** Define consent, retention, backup, restoration, and access-audit procedures for any non-demo patient data.

## 12. End-to-end demonstration plan

1. Start FastAPI and Streamlit, then sign in with a development account for the chosen role.
2. As administrator, create or open a camp and show its schedule, capacity, location, and specialty.
3. Show doctor/resource allocation and the operational dashboard.
4. As a patient, open the profile, add medical history, and register for an available camp with visit intake.
5. Show the system's triage priority, generated token, and queue position/wait estimate.
6. As a doctor, call the next patient, save a consultation, and complete the token; if demonstrating IPD, admit the patient to a free bed and discharge them.
7. Submit a demo intake that triggers an emergency alert and inspect the alert, token promotion, notifications, and response metrics through the available dashboard/data views. The standalone emergency pages need to be added to navigation before demonstrating their acknowledgement and resolution controls through the UI.
8. Return to administrator analytics and show camp performance, queue health, bed occupancy, resources, and emergency metrics.
9. Show user management through the admin page and FastAPI Swagger documentation. Keep the API local because its routes do not currently enforce authentication.
10. Ask the assistant a public camp question and a role-appropriate account question. Use seeded/demo data and explain that live model responses depend on provider connectivity.

## Conclusion

The project developed from a database and CRUD foundation into a modular medical-camp coordination application. The current source connects role-based Streamlit pages to shared service and CRUD layers, a 23-table SQLAlchemy model, SQLite persistence, and a FastAPI account-management API. Its implemented workflows span camp planning, patient history and registration, rule-based triage, digital tokens, doctor queues and consultations, inpatient beds, resources, emergencies, analytics, and a role-aware assistant.

The Git history documents development from 16 November through the latest repository changes on 19 December 2026. The assistant is the newest major addition. Before the system is used outside a controlled demonstration, the team should add API authorization, establish database migrations and deployment safeguards, verify external provider behavior, and obtain qualified review of clinical rules.

# Milestone 2 — Additional Features and Implementation Report

## Smart Event Planning Platform with Resource Coordination System
### Medical Camp Management module

**Prepared for:** Mentor review and team presentation  
**Team size:** Five members  
**Report scope:** Features implemented for Milestone 2 only

---

## 1. Milestone 2 overview

Milestone 2 adds an interactive, role-based medical-camp workflow. Its focus is how a user signs in, how a patient is registered and triaged, how the patient enters a smart queue, how doctors process queue tokens, and how urgent cases are coordinated through emergency alerts.

The key implementation areas covered in this report are:

1. Login, patient account creation, and role-specific access.
2. Patient medical history, camp intake, and automatic triage.
3. Priority-based queue management, doctor assignment, and wait-time estimates.
4. Emergency alerts, response tracking, and in-app notifications.

The connected workflow is:

```text
Sign in → select or create camp registration → record patient intake
        → calculate triage priority → create queue token
        → doctor calls and completes patient
        ↘ urgent case: create emergency alert → assign/respond/resolve
```

## 2. Milestone 2 objectives

- Give each user a login and restrict features according to their role.
- Let patients maintain their own profile and reusable health history.
- Capture a patient’s current symptoms and condition for each camp visit.
- Use configurable triage rules to identify cases requiring earlier attention.
- Organize waiting patients and give doctors practical queue controls.
- Show patients an estimated wait and their camp’s time and location.
- Coordinate urgent incidents and preserve a record of the response.

## 3. Added application flow and how features connect

### 3.1 Login and role routing

The application begins with a login screen and a patient self-registration option. Once a user logs in, the application keeps their user ID, display name, role, and—when linked—their patient profile ID in Streamlit session state. That information determines which pages appear and is checked again by page-level role guards.

The four roles are:

- **ADMIN:** manages camps, patient registrations, staff accounts, settings, and emergency coordination.
- **COORDINATOR:** accesses camp and resource coordination pages.
- **DOCTOR:** accesses the doctor’s queue, consultation workspace, and assigned emergency alerts.
- **PATIENT:** accesses their own profile/history, available camps, registrations/tokens, and notifications.

Passwords are stored as salted PBKDF2-HMAC-SHA256 hashes. Patient data services compare the requested patient ID with the signed-in patient ID before providing patient-specific data.

### 3.2 Registration and triage

For a camp registration, the application records the selected camp, patient type (outpatient or inpatient), symptoms, symptom duration, severity, and relevant intake details. It verifies that the camp is open for registration, has remaining capacity, and that the patient has not already registered for that camp. It also validates the configured severity and duration ranges.

The triage service assigns a priority using editable settings. It considers configured symptom keywords and severity mappings, followed by age and pregnancy rules where no higher-priority condition applies. The result is one of the configured queue priorities, such as `NORMAL`, `SENIOR`, `URGENT`, or `EMERGENCY`.

The registration, its intake record, and its token are saved as one transaction. If a part of that operation fails, the service rolls back the transaction to avoid leaving a partly created registration behind.

### 3.3 Smart queue and doctor workflow

Each camp registration receives one token. Token numbers are sequential within a camp. The live queue includes waiting and in-consultation tokens and sorts them by configured priority, then by token number. A waiting normal-priority token can age to the next configured priority after the configured time limit.

Doctors allocated to a camp can call the next patient, complete a patient, or skip a token. When **Call Next** is selected, the application first marks overdue called tokens as no-shows, then calls the highest-ranked waiting token for that doctor. It stores the call time and changes the token status to `IN_CONSULTATION`. Completing a token records its completion time and marks its camp registration as completed.

Doctor allocation prefers active doctors assigned to the selected camp whose specialty matches the camp type. Among eligible doctors, the application prefers the doctor with the shortest active queue. The doctor workspace prevents a doctor who is already handling a patient from calling another one.

### 3.4 Patient wait and camp information

The patient’s token page displays the camp’s scheduled date, start/end time, and venue. The application reads these from the selected camp and its linked location.

The estimated waiting time is:

```text
Estimated wait = number of queue positions ahead × average consultation duration
                 ÷ number of active doctors allocated to that camp
```

The queue position is based on the current priority-ordered queue. Once at least ten completed consultation durations are available, the application uses their average. Before that, it uses configured doctor consultation averages or the configured default. The estimate can change as the queue moves or doctor availability changes; it is not a guaranteed appointment time.

### 3.5 Emergency response

An emergency can be created manually by an administrator or automatically when intake triage matches configured alert-trigger priorities. For an alert tied to a registration, the emergency service can promote the patient’s token according to alert severity.

The service searches for active doctors allocated to the camp. It prefers a free doctor whose specialty matches the emergency or camp configuration, then another free doctor with a shorter queue. If all allocated doctors are busy, it assigns the shortest-queue doctor and records that the normal queue should pause. If there is no allocated doctor, the service records the escalation for administrators and coordinators.

Alerts move through `OPEN`, `ACKNOWLEDGED`, and `RESOLVED` states. A response log records alert creation, token promotion, doctor assignment or escalation, acknowledgement, and resolution. The application also stores in-app notification rows for appropriate users. Critical alerts can include camp staff when that setting is enabled.

## 4. Feature implementation details

### 4.1 Authentication and account management

- Patient self-registration creates a patient login account.
- Login normalizes email to lowercase and verifies the password hash.
- Only an administrator can create privileged staff accounts.
- Administrators can activate/deactivate accounts and reset passwords.
- Navigation and page guards enforce the selected role.
- Patient services enforce ownership checks for profile, registration, and notification data.

### 4.2 Patient profile and camp intake

- Reusable medical history includes chronic conditions, allergies, medications, surgeries, family history, and blood group.
- Camp-specific intake includes current symptoms, duration, severity, temperature/blood-pressure text, pregnancy status, emergency contacts, and notification consent.
- Camp registration validates status, capacity, duplicate registration, severity, and duration.
- Camp type and city support camp-specific matching and patient display.

### 4.3 Queue and consultation lifecycle

Queue token states include `WAITING`, `IN_CONSULTATION`, `COMPLETED`, `SKIPPED`, and `CANCELLED`. Registration statuses separately track the camp visit, such as `REGISTERED`, `CHECKED_IN`, `COMPLETED`, and `CANCELLED`.

The queue uses configurable priority order and aging/no-show rules. Wait estimates use completed consultation durations when there is enough data; otherwise configured averages provide a fallback. A doctor’s call/complete/skip actions update the token’s lifecycle, and completion also closes the corresponding registration.

### 4.4 Emergency lifecycle and metrics

Emergency records store severity, description, camp, optional registration, raising user, assigned doctor, status, and timestamps. Response logs provide a chronological audit trail. The admin emergency page reports active/total alerts and average acknowledgement/resolution durations based on stored timestamps.

Notifications are visible inside the application. Real email and SMS delivery are not implemented; the current notification delivery function is a placeholder.

## 5. Five-member presentation division

The **team leader presents the largest section**: introduce the M2 scope, connect all four added areas, lead the end-to-end demonstration, explain the important workflow limitations, and close the presentation. The other four members each own one focused feature topic.

### Member 1 — Team Leader: Milestone 2 integration and end-to-end demonstration

**Topic name:** “How the Milestone 2 workflow works as one system”  
**Suggested share:** about 30–35% of the presentation

**Explain:**

- What additional user-facing workflow this milestone delivers.
- How login role, registration, triage, queue, doctor action, and emergency response connect.
- The end-to-end live demo from a camp registration through token completion.
- Which data the patient and doctor see at each step.
- The difference between estimated wait and guaranteed appointment time.
- Current limitations, future improvements, and the closing summary.

**Suggested speaking notes:**

> “I’ll explain the complete Milestone 2 workflow. A user signs in under a role, and that role controls the pages and actions available. A patient registration captures the patient’s current condition. Triage determines the token priority, the queue orders patients, and the doctor calls and completes the token. If the intake indicates an urgent case—or an administrator raises an alert—the emergency workflow assigns a doctor where possible and records the response. I’ll demonstrate these connected steps and then explain the current limitations.”

**Leader’s demonstration order:**

1. Sign in as Admin and show the camp and its allocated doctor.
2. Create a routine test registration; show the registration ID, token, and priority.
3. Show the patient-facing token/time/place view when a linked patient account is available.
4. Sign in as the allocated Doctor; call the token and complete it.
5. Use a separate test case or manual admin action to show an emergency alert, acknowledgement, resolution, and response log.
6. Summarize what is implemented and what remains future work.

### Member 2 — Authentication and role-based access

**Topic name:** “User accounts, login, and role-specific workspaces”

**Explain:**

- Patient self-registration and account login.
- Password hashing and why passwords are not stored in plain text.
- The four roles and their respective workspaces.
- Role guards and patient data ownership checks.
- Admin account activation/deactivation and password reset.

**Suggested speaking notes:**

> “The application has Admin, Coordinator, Doctor, and Patient roles. After login, the app stores the user identity and role for the browser session and uses it to show the right workspace. Page guards check authorization, and patient services check record ownership. Passwords are stored as salted hashes. An administrator can manage staff accounts and reset passwords.”

### Member 3 — Patient registration and automatic triage

**Topic name:** “Patient intake, health history, and priority assignment”

**Explain:**

- Difference between reusable patient history and intake for one camp visit.
- Camp registration details such as patient type, symptoms, duration, and severity.
- Capacity, camp-status, duplicate, and range validations.
- Configurable keyword, severity, age, and pregnancy-based triage rules.
- How triage priority is passed to token generation and can trigger an alert.

**Suggested speaking notes:**

> “The patient’s reusable health history is kept separately from the current intake for a camp visit. For each registration, the app validates the camp and intake fields, then applies configured triage rules to select a priority. That priority is used by the queue and, for configured urgent priorities, can also initiate an emergency alert.”

### Member 4 — Smart queue and wait-time estimation

**Topic name:** “Priority queue, doctor allocation, and token lifecycle”

**Explain:**

- Sequential token numbers per camp and one token per registration.
- Priority ordering and normal-token aging.
- Specialty-aware, shortest-queue doctor allocation.
- Call Next, no-show, complete, and skip transitions.
- Wait-time formula and the completed-consultation average fallback.
- Patient display of token, status, estimated wait, camp hours, and venue.

**Suggested speaking notes:**

> “The queue sorts by priority and then token number. The doctor assignment considers camp specialty and workload. When the doctor calls the next patient, the token moves to consultation; completing it also completes the camp registration. The wait estimate uses queue positions, average consultation duration, and active allocated doctors. The estimate updates as conditions change.”

### Member 5 — Emergency coordination and response tracking

**Topic name:** “Emergency alerts, doctor assignment, and response audit”

**Explain:**

- Manual admin alerts and automatic triage alerts.
- Severity and alert lifecycle.
- Token promotion for linked registrations.
- Matching/free doctor assignment, busy-doctor fallback, or escalation.
- In-app notifications and response logs.
- Acknowledgement and resolution metrics; email delivery limitation.

**Suggested speaking notes:**

> “An alert may be raised by an administrator or by a configured triage rule. The service records its severity and status, promotes the linked token where applicable, and searches for a suitable doctor allocated to that camp. If no doctor is available it escalates to administrators and coordinators. A response log records actions and the app stores in-app notifications; email delivery is not implemented yet.”

### Presentation handoffs

1. **Leader → Member 2:** “I’ve introduced the connected workflow. Member 2 will explain how users sign in and how their role controls access.”
2. **Member 2 → Member 3:** “Now that the user is in the correct workspace, Member 3 will explain the patient intake and triage process.”
3. **Member 3 → Member 4:** “Triage produces the priority that Member 4 will show in the queue and doctor workflow.”
4. **Member 4 → Member 5:** “Member 5 will explain how urgent conditions become coordinated emergency responses.”
5. **Member 5 → Leader:** “I’ll hand back to the leader for the complete demonstration, limitations, and conclusion.”

## 6. Recommended live demo preparation

- Use a camp that is open for registration and has at least one active doctor allocation.
- Use test/demo patient data rather than real medical information.
- Have Admin and Doctor sessions ready in separate browser profiles or windows.
- Use an existing linked patient login for the patient view; the admin-created patient form does not currently link its new profil  e to an existing login.
- Use routine symptoms for the normal queue demonstration and a separate test case for the emergency demonstration.
- Do not delete the seeded accounts or reset the database during the presentation.
- Explain that the queue wait is an estimate and notifications currently appear in-app only.

## 7. Validation and tests

Automated tests are included for the M2 feature areas:

- Authentication, password behavior, privileged-account protection, and patient ownership.
- Reusable history, registration intake, triage priority, and invalid/duplicate registration rules.
- Token numbering, priority aging, wait-time calculation, doctor selection, no-show handling, and token uniqueness.
- Emergency doctor assignment, escalation, critical-alert notifications, response metrics, and automatic alerts from triage.

The tests use isolated database fixtures. This report does not claim a fresh test run for the presentation; the team can run `python -m pytest -q` before presenting if it wants to report a current result.

## 8. Current limitations and future improvements

1. **Existing patient selection:** The admin registration screen creates a new patient profile instead of allowing the admin to search for and select an existing profile. This can lead to duplicate name/phone conflicts.
2. **Account/profile linking:** The admin-created patient profile is not linked to an existing patient login by that screen. Patient self-registration is for the signed-in patient’s own linked profile and cannot register another person.
3. **Duplicate camp registration:** The same patient cannot register twice for the same camp. A cancelled row still counts as an existing registration for duplicate prevention. Deleting the patient is blocked while registrations exist; dependent emergency records may also constrain registration deletion.
4. **Generic account errors:** Login errors do not distinguish wrong password, inactive user, or unknown email. A database integrity conflict during patient account creation may also be reported using a generic duplicate-email message.
5. **No external notification delivery:** Notifications are stored in-app. Email/SMS integrations are future work.
6. **Schema migration:** The current SQLite setup creates missing tables but does not migrate existing columns. A migration approach is needed before persistent schema changes.
7. **Consultation timing and live updates:** Actual consultation-duration averages require consultation start/end data; the user interface does not provide a complete clinical consultation timing workflow. Queue views refresh on Streamlit reruns rather than continuous real-time polling.

## 9. Future development priorities

- Add patient search/select to admin registration and explicit login-profile linking.
- Improve duplicate and login error messages so users know what action to take.
- Add a safe cancel/re-register flow with an audit trail and dependent-record handling.
- Integrate email or SMS notifications with consent and configuration controls.
- Add database migrations for persistent environments.
- Complete clinical consultation and inpatient workflows and capture actual consultation times.
- Add controlled queue refresh and deployment/security review.

## Conclusion

Milestone 2 adds the connected user-facing workflows for authentication, patient intake and triage, priority queue processing, doctor actions, and emergency response. Its central result is the path from a patient’s camp registration to a doctor completing the token, with an emergency coordination path for urgent cases. During the presentation, the team should demonstrate this flow and clearly identify the existing patient selection/linking and notification-delivery limitations as future improvements.

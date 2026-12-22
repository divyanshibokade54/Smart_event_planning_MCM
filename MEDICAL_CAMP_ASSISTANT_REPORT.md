# Medical Camp Assistant — Project Status Report

**Project:** Medical Camp Management System  
**Report date:** 20 December 2026  
**Scope:** Assistant behavior, provider integration, data access and safety, chat UI, login routing, test status, and open work.

## 1. Executive summary

The project has moved from a small keyword chatbot to a role-aware assistant service that can use approved database tools and sequentially try multiple OpenAI-compatible LLM providers. The assistant UI is available both as a floating widget and as a full page. Both surfaces use the same Streamlit session history. Patient and staff identity is derived from the authenticated application session; the model does not choose an identity or get direct database access.

The current local provider order is `gemini,groq,none`. In the application's logs, Gemini has returned HTTP 503 and timed out. Groq has returned HTTP 400, classified by the service as `tool_calling_unsupported`. The assistant therefore answers with its local fallback. A likely Groq request compatibility issue was found and fixed: Chat Completions tool definitions no longer include the extra `strict` field. Automated tests pass, but live provider success after that change has not yet been confirmed from this environment.

The authentication routing issue was also addressed. Login and registration screens are now selected from the main app using root query routes (`/?auth=login` and `/?auth=register`). This avoids treating `/login` as a real Streamlit base path, which produced browser requests such as `/login/_stcore/health` and 404 errors. Doctor login/logout was exercised with Streamlit AppTest; the app returned to the public home without exceptions.

## 2. Current status at a glance

| Area | Status | Notes |
|---|---|---|
| Assistant backend | Implemented | `services/llm_assistant_service.py` |
| Provider order and failover | Implemented | Sequential Gemini → Groq → local fallback, configured in `.env` |
| Chat Completions | Implemented | Default for all providers; OpenAI can opt into Responses API |
| Groq tool schema compatibility | Code adjusted | `strict` removed from Chat Completions function definitions; live success still needs confirmation |
| Gemini live availability | Currently failing in reported run | HTTP 503 and timeout; likely upstream availability/overload |
| Patient-specific tools | Implemented | Token, wait estimate, registrations, notifications derive identity from session |
| Doctor allocations | Implemented | Named camp lookup; asks which camp if none is named |
| Role-specific assistant UI | Implemented | Full page and floating widget share history |
| Provider caption/fallback notice | Implemented | Shown under assistant answers |
| Admin chatbot log screen | Not found in current app | Provider names are written to application logs, but no dedicated admin log view was located |
| Login and registration routes | Implemented | Root query routes; old direct `/login` path should not be used |
| Automated tests | Passing | `66 passed` in the latest full test run |
| Live provider diagnostic | Inconclusive here | Diagnostic requests from this execution environment returned connection errors |

## 3. How the assistant works

### Request flow

1. The widget or full chatbot page stores the user's prompt in `st.session_state["chatbot_messages"]`.
2. `chatbot/chat_widget.py` constructs an `AssistantIdentity` from the signed-in Streamlit session. Public users receive a public identity.
3. `services/llm_assistant_service.py` checks message limits and the configured emergency phrases.
4. Some high-value intents are answered directly by application tools before contacting a model. This includes a logged-in patient's token/registration/notification questions and camp doctor allocation questions.
5. For other questions, the service tries configured providers one at a time. Each provider receives the prompt, configured recent conversation history, system instructions, and only the tools allowed for that role.
6. The application validates every tool name and argument, executes the read-only function against the database, then returns that tool's result to the model.
7. If a provider fails, the service attempts the next one. If all remote providers fail, it uses local knowledge/keyword responses and displays a fallback notice.

The same request is never sent to multiple providers concurrently. The service does not send the full database to a provider. A user message and configured recent chat turns are part of the model request, so real patient data should not be entered until provider privacy and retention terms have been reviewed.

### Provider configuration

Provider configuration is read from `.env`; `.env.example` documents the variables. The provider order read by the diagnostic was `gemini, groq, none`. API keys are not printed by the diagnostic or included in this report.

| Setting | Purpose |
|---|---|
| `LLM_PROVIDER_ORDER` | Comma-separated provider order; `none` is appended as the local fallback |
| `<PROVIDER>_API_KEY` | Provider credential; never sent to browser code or printed |
| `<PROVIDER>_BASE_URL` | OpenAI-compatible endpoint where required |
| `<PROVIDER>_MODEL` | Model identifier |
| `<PROVIDER>_API_STYLE` | `chat` by default; `responses` is allowed only for OpenAI |
| `LLM_TIMEOUT_SECONDS` | Per-request timeout used by the assistant client |
| `LLM_MAX_OUTPUT_TOKENS` | Upper bound on generated output |
| `LLM_MAX_TOOL_ROUNDS` | Bound on assistant tool-calling rounds |
| `LLM_PROVIDER_COOLDOWN_SECONDS` | Cooldown duration after rate-limit errors |
| `LLM_HISTORY_TURNS` | Number of recent user/assistant turns retained in provider context |
| `LLM_MAX_MESSAGES_PER_MINUTE` | Per-session/user request limit |
| `LLM_MAX_MESSAGE_LENGTH` | Maximum accepted prompt length |

At the time the environment was checked, Gemini and Groq API keys were present, while an OpenAI API key was not present. The configured models observed were `gemini-4-hydrogen` and `openai/gpt-oss-120b`. This report intentionally does not contain any credential values.

### API request format

The initial Gemini integration used the Responses API shape, which caused a Gemini 404 because that endpoint expects Chat Completions compatibility. The service now uses `client.chat.completions.create(...)` for Gemini, Groq, OpenRouter, and Ollama. OpenAI uses Chat Completions by default and uses Responses only if `OPENAI_API_STYLE=responses` is explicitly configured.

Chat Completions tool responses are read from `choices[0].message.tool_calls`. The service appends the assistant tool-call message, executes each allowed function locally, appends a `role: tool` result for each call, and calls the provider again. The loop is bounded. Unknown tools, invalid JSON arguments, unexpected arguments, and role-ineligible tools are rejected by application code.

The latest fix removed `strict: true` from the Chat Completions tool-function payload. That parameter was extra to the standard function definition sent to the OpenAI-compatible providers and was a plausible source of Groq's HTTP 400. Server-side validation remains unchanged. Groq documents `openai/gpt-oss-120b` as supporting local function tool use; this makes a request-shape mismatch more likely than the model lacking tool support. See [Groq's local tool-calling documentation](https://console.groq.com/docs/tool-use/local-tool-calling).

## 4. Assistant tools and authorization

Tools are defined in `services/llm_assistant_service.py`. They are read-only and role-filtered.

| Tool | Access and purpose |
|---|---|
| `list_medical_camps` | Public camp listing; default availability comes from the `camp.public_available_statuses` application setting |
| `get_camp_details` | Public details for a named camp |
| `list_active_doctors` | Public active-doctor and specialization lookup |
| `get_camp_doctor_allocations` | Public doctor allocation lookup for a named camp |
| `search_help_knowledge` | Searches approved help content in `chatbot/knowledge` |
| `emergency_guidance` | Returns fixed emergency guidance from approved knowledge content |
| `get_camp_resources_summary` | Admin, coordinator, and doctor resource summary |
| `get_my_registrations` | Patient's own registrations only |
| `get_my_token_status` | Patient's own tokens, position, and predicted wait |
| `get_my_notifications` | Patient's own notifications only |
| `get_my_queue` | Doctor's assigned queue |
| `get_dashboard_summary` | Admin/coordinator dashboard summary |
| `get_open_alerts` | Admin/coordinator open emergency alerts |

Patient identity and patient ID come from the session's authenticated user/profile. The model cannot pass a different patient ID to retrieve another patient's details. Every tool call is checked against the role allowlist, validates permitted argument names and types, and returns JSON-safe data. Emergency messages are handled before provider calls and do not ask a model to diagnose or prescribe.

## 5. Answer behavior and knowledge content

- Patient questions about tokens, registrations, and notifications use real tools. If a patient has no token, the local response points them to registration as the next step.
- Token responses include a predicted wait when the queue service can calculate one.
- Camp-doctor allocation intent calls the allocation function. If the user has not named a camp, the assistant asks which camp and supplies camp-name quick replies.
- “Available” and “upcoming” camp status values are read from `app_settings`; defaults seed `PLANNED` and `ONGOING`.
- Dates, times, and enum values are formatted for people rather than displayed as Python objects or raw enum class names.
- English/Hinglish detection, role-specific quick replies, answer variants, safety copy, and help content are stored under `chatbot/knowledge`.
- The system prompt is also read from the knowledge directory. Tool results, not model guesses, supply database facts.
- Some role-specific answers are intentionally application-generated before a provider call. For example, patient token data is not sent out merely to have a model restate it.

## 6. Chat UI status

`chatbot/chat_widget.py` renders the floating assistant. `chatbot/chatbot_ui.py` renders the full-page assistant. Both use the same session-state history key, so switching between them preserves the conversation in the current Streamlit session. The floating widget is suppressed on the full assistant page.

The widget has a fixed viewport-aware popover, an internal scrolling message area, quick replies, a composer, provider attribution, a fallback reason, and a clear-conversation action. The safety notice appears once in whichever chat surface is active. The widget uses a small `components.html` script to scroll the message area to the newest answer; Streamlit currently prints a deprecation warning for that call.

**Remaining visual issue:** the narrow widget screenshot shows the `Send` button text wrapping into two lines, and quick-reply labels wrap heavily on a narrow panel. The full-page chat input remains at the bottom of its page. Light/dark/mobile browser rendering has not been fully verified end-to-end in a real browser after the latest provider change.

## 7. Provider errors observed and interpretation

The application logs reported:

```text
assistant_provider_failed provider=gemini status_code=503 reason=provider_error
assistant_provider_failed provider=groq status_code=400 reason=tool_calling_unsupported
assistant_provider_failed provider=gemini status_code=None reason=timeout
```

These messages mean the assistant exhausted remote providers for those requests and returned its local fallback. They do not mean login failed or that the database tools were run against the wrong patient.

### Gemini

The app observed HTTP 503 and client timeouts while using `gemini-4-hydrogen`. A 503 is an upstream service availability failure. Google's Gemini forum has described recent 503 cases as temporary service overload; that corroborates the type of failure but does not prove the exact cause for this API project. See [Google's Gemini API forum response](https://discuss.ai.google.dev/t/gemini-3-8-flash-background-interactions-fail-with-deadline-exceeded/204166).

### Groq

The app's short log only records provider, HTTP status, and a classified reason; it does not include the response body. Thus it did not show the exact validation message behind the 400. The code's extra `strict` tool-definition field was removed and a regression assertion was added. The current mock suite passes. A real Groq diagnostic still needs to be run from the user's PowerShell environment to confirm whether the 400 is resolved or whether another payload field needs adjustment.

### Why the same lines repeat

Each new assistant prompt is a new sequential failover attempt. The service applies a configurable cooldown after rate-limit errors (429); the displayed log examples are 503, timeout, and 400, so they are retried on later user messages. The local fallback is expected to answer when remote providers fail.

### Live diagnostic result from this work environment

`python -m chatbot.check_llm` was run. In this execution environment, both Gemini and Groq returned SDK `APIConnectionError: Connection error`, with no HTTP status available. The command did not reveal API keys. Network restrictions here prevented confirming the user's provider accounts directly. The local application logs remain the evidence of the 503 and 400 responses from the user's runtime.

## 8. Login, registration, and logout routing work

### Original failure

Login and registration were run by `app.py` using `runpy`; they were not registered Streamlit pages. Calls such as `st.switch_page("app.py")`, `st.switch_page("pages/login.py")`, and `st.switch_page("pages/home.py")` therefore raised “Could not find page” errors. An earlier HTML iframe redirect also attempted to navigate the top-level browser from `about:srcdoc`, which the browser sandbox blocked.

### Current behavior

- `app.py` owns public route selection and executes the dedicated `pages/login.py` or `pages/register.py` screen based on the `auth` query parameter.
- Home page links use `/?auth=login` and `/?auth=register`, keeping the browser on the Streamlit root path.
- The root query routes avoid the `/login/_stcore/health` and `/login/_stcore/host-config` 404 requests seen when `/login` was treated as a page path.
- Back-to-Home and Go-to-Login actions are native Streamlit link buttons.
- After successful login, session identity is set and the app reruns to build the navigation for that role.
- Logout clears login identity and chat history, then reruns to public home.
- Demo cards fill the configured role username; they do not expose credentials in the card copy. The login demo cards use vector icons rather than emoji text.

The doctor login/logout flow was exercised with Streamlit AppTest: role became `DOCTOR`, the logout run had no exception, and the public home rendered afterward. This is not a real-browser hand test for every role. If an old browser tab is still at `/login`, navigate to `http://localhost:8501/` and use the Home page link; internal navigation no longer depends on that legacy path.

## 9. Test and environment history

### Latest test run

```powershell
.\venv\Scripts\python.exe -m pytest -q tests
```

Result after removing the Chat Completions `strict` field:

```text
66 passed in 10.98s
```

The tests cover provider configuration and fallback order, Chat Completions request and tool-call round trips, mocked provider failover, Gemini 404 to Groq failover, all-provider failure to local fallback, rate-limit cooldown, tool validation and role access, assistant quality, and auth route resolution. `tests/test_assistant_quality.py` includes exactly 20 sample questions for each of PATIENT, DOCTOR, ADMIN, and PUBLIC (80 total). It uses an in-memory seeded database and mocked model behavior; it does not call real providers.

### Earlier test environment blockers

- An early pytest invocation failed to import `services`/`database`/`crud` during collection. The test package and pytest configuration were added so the project root imports consistently.
- The virtual environment had broken/incomplete package files. Pytest first failed because `colorama` lacked `AnsiToWin32`; a later startup failed because `google.protobuf.symbol_database` lacked `Default`.
- Streamlit expected Altair's `vegalite.v5`, while the installed Altair major version was 6. `requirements.txt` now constrains Altair to `>=5,<6`; the local venv was repaired to Altair 5.5.0.
- Tests subsequently collected and passed. Local package repair inside `venv` is not a source-code change and should not be treated as part of a fresh deployment setup.

### Non-blocking startup warnings

The user's Streamlit startup log showed:

- a `websockets`/`uvicorn` warning for reverse proxies that forward non-ASCII headers;
- Streamlit deprecations for `st.components.v1.html` and `use_container_width`.

The server still reported “Uvicorn server started” and printed the local URL. These warnings are not the same as the old auth-page path 404 or the LLM provider errors. The deprecations and narrow widget layout remain cleanup items.

## 10. Files and responsibilities

| File | Responsibility |
|---|---|
| `services/llm_assistant_service.py` | Provider config, failover, tools, identity/role checks, response formatting, fallback |
| `chatbot/check_llm.py` | Safe per-provider connectivity and tool-call diagnostic; keys are redacted |
| `chatbot/chat_widget.py` | Floating widget, shared history, provider caption and fallback notice |
| `chatbot/chatbot_ui.py` | Full assistant page, quick replies, shared history |
| `chatbot/chatbot_service.py` | Chat history initialization/clearing and legacy keyword functions |
| `chatbot/knowledge/` | System prompt, help content, answer variants, intent and quick-reply settings |
| `app.py` | Role navigation, public/auth routing, logout, and widget placement |
| `home.py` | Public landing page and root-query login/registration links |
| `pages/login.py` | Dedicated login UI and demo account cards |
| `pages/register.py` | Patient-only registration UI |
| `utils/auth_navigation.py` | Auth route resolution and rerun helper |
| `database/default_settings.py` | Seed defaults for camp availability, queue, triage, notifications, and resources |
| `.env.example` | Provider and app configuration template without real keys |
| `tests/test_llm_assistant_service.py` | Mocked provider and tool behavior tests |
| `tests/test_assistant_quality.py` | 80 role-specific seeded-data question cases |
| `tests/test_auth_navigation.py` | Auth query-route and rerun helper tests |

## 11. Outstanding work

1. Run `python -m chatbot.check_llm` on the same machine/network as Streamlit and confirm Groq reports both request success and tool-call success after the strict-field fix.
2. If Groq still returns 400, retain and share the diagnostic's exact error text (the command redacts keys); the current application logger intentionally omits provider response bodies.
3. Recheck Gemini later or choose a healthier configured provider order if its 503/timeouts continue. The order is configuration, not a code constant.
4. Add an admin-only chatbot log view if admins need to browse provider/error events in the UI. Provider names are currently logged, and answer captions show the source, but a dedicated view was not found.
5. Fix the small widget's `Send` text wrapping and verify light mode, dark mode, mobile width, input visibility, and auto-scroll in a real browser.
6. Replace deprecated Streamlit calls when practical and assess the `uvicorn`/`websockets` warning if the app is deployed behind a reverse proxy.
7. Hand-test admin, coordinator, doctor, patient login, patient self-registration, Back to Home, and logout in a browser after a clean server restart. The latest automated UI smoke check covered Doctor login/logout only.

## 12. Verification commands

Run these in PowerShell from the project directory:

```powershell
.\venv\Scripts\python.exe -m pytest -q tests
.\venv\Scripts\python.exe -m chatbot.check_llm
.\venv\Scripts\python.exe -m streamlit run app.py
```

The first command should end in `66 passed`. The diagnostic should show one section per configured provider, report key presence without printing key contents, and report request/tool-call results or exact errors. A remote-provider success should include `success: yes` and `tool-calling success: yes`; if all remote providers fail, `none` reports local keyword fallback.


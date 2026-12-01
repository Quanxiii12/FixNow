# FixNow — System Architecture Document

**Document Version:** 1.1
**Document Status:** Implementation-Aligned Architecture Specification
**Related Documents:**
- `01_business_requirements.md`
- `02_functional_requirements.md`

**Product:** FixNow — AI-Powered Appliance Repair Request Management System
**Architecture Style:** Modular Python Application with AI Processing, Persistent Local Storage, and Cloud-Based Workflow Integration
**Last Updated:** December 1, 2026

---

## 1. Architecture Overview

FixNow is designed as a modular AI-assisted request intake and automation system for appliance repair businesses.

The architecture combines a Python application, a locally hosted AI inference runtime, persistent SQLite storage, an outbound delivery queue, and cloud-based workflow automation.

The system separates conversational processing and AI decision support from external business integrations.

The Python application is the primary application layer. It controls the Telegram interaction, manages conversation state, invokes AI analysis, validates structured results, applies deterministic business rules, and manages reliable delivery of completed requests.

Ollama provides the local AI inference environment. SQLite stores active conversations and pending delivery records. n8n Cloud handles authenticated request intake, duplicate detection, Google Sheets integration, and conditional manager notifications.

The architecture is based on the following responsibilities:

- **Python** — application orchestration, conversation management, validation, business rules, and delivery control.
- **Ollama** — local language model inference and structured request analysis.
- **SQLite** — persistent conversation state and outbound request queue.
- **n8n** — external workflow execution, request validation, duplicate checks, and integrations.
- **Google Sheets** — shared operational request register.
- **Telegram** — customer interaction and manager notifications.

The current implementation is a single-business deployment model. It is not a multi-tenant SaaS platform.

## 2. Architectural Goals and Principles

The architecture follows these principles:

### 2.1. Separation of Concerns

Each application module has a clearly defined responsibility.

AI analysis, business rules, application control flow, persistence, and external delivery are implemented as separate logical components.

### 2.2. AI and Business Logic Separation

The language model is responsible for interpreting customer messages and extracting structured information.

Python remains responsible for:

- Schema validation.
- Conversation control.
- Clarification limits.
- Human-review decisions.
- Request identification.
- Persistence.
- External delivery.

AI-generated output must not independently control critical application operations.

### 2.3. Reliable Request Delivery

Completed requests are stored in SQLite before external transmission.

The Outbox mechanism allows pending requests to survive application restarts and provides scheduled retries after failed delivery attempts.

### 2.4. Idempotent External Request Processing

Each request has a stable UUID-based identifier.

The identifier is used to prevent duplicate local Outbox records and duplicate Google Sheets rows when a request is submitted more than once.

### 2.5. Human Oversight

Requests involving complaints, possible risks, uncertainty, or unresolved information are flagged for human review.

The system assists the service team rather than replacing business judgement.

### 2.6. Configurable Integrations

Deployment-specific values, including Telegram credentials, Ollama configuration, and n8n connection details, are provided through environment configuration rather than embedded in application source code.

## 3. Technology Stack

| Layer | Technology | Architectural Responsibility |
|---|---|---|
| Application language | Python | Core application logic and orchestration. |
| Application entry point | `main.py` | Starts the FixNow application. |
| Telegram integration | Telegram Bot API | Customer messaging and bot interaction. |
| Python Telegram framework | python-telegram-bot | Update handling, command routing, and scheduled background jobs. |
| AI runtime | Ollama | Local model inference. |
| AI model | Configured Qwen model | Conversational request analysis and structured information extraction. |
| AI communication | Ollama Python client | Sends conversation messages and receives model output. |
| Data validation | Pydantic | Validates structured request analysis. |
| HTTP integration | HTTPX | Sends completed requests to the n8n webhook. |
| Local persistence | SQLite | Stores active conversations and outbound requests. |
| Workflow automation | n8n Cloud | Handles external request processing and integrations. |
| Operational request register | Google Sheets | Stores structured request records. |
| Configuration management | Environment variables and python-dotenv | Separates deployment configuration from application code. |
| Development environment | PyCharm | Project development and maintenance. |

## 4. High-Level System Architecture

The architecture is divided into two main environments:

1. **Application environment** — the host running the Python application, SQLite, and Ollama.
2. **Cloud integration environment** — n8n Cloud, Google Sheets, and the manager Telegram notification integration.

### 4.1. Logical Architecture Diagram

```mermaid
flowchart TB
    CUSTOMER["Customer"]
    TELEGRAM["Telegram Bot API"]

    subgraph APP["FixNow Application Environment"]
        MAIN["main.py"]
        BOT["Telegram Bot Controller"]
        PROCESSOR["Request Processor"]
        AI["AI Processing Module"]
        RULES["Business Rules"]
        SCHEMA["Pydantic Schemas"]
        OLLAMA["Ollama / Qwen"]
        DB[("SQLite")]
        OUTBOX["Outbox Delivery Worker"]

        MAIN --> BOT
        BOT --> PROCESSOR
        PROCESSOR --> AI
        AI --> OLLAMA
        OLLAMA --> AI
        AI --> SCHEMA
        PROCESSOR --> RULES
        BOT <--> DB
        OUTBOX <--> DB
    end

    subgraph CLOUD["Cloud Integration Environment"]
        WEBHOOK["Authenticated n8n Webhook"]
        VALIDATE["Required Field Validation"]
        DUPLICATE["Duplicate Request Check"]
        SHEETS[("Google Sheets")]
        REVIEW{"Human Review Required?"}
        MANAGER["Manager Telegram Notification"]
    end

    CUSTOMER <--> TELEGRAM
    TELEGRAM <--> BOT

    PROCESSOR --> BOT
    OUTBOX -->|"HTTPS POST + Header Auth"| WEBHOOK
    WEBHOOK --> VALIDATE
    VALIDATE --> DUPLICATE
    DUPLICATE <--> SHEETS
    DUPLICATE -->|"New Request"| SHEETS
    SHEETS --> REVIEW
    REVIEW -->|"Yes"| MANAGER
```

The diagram represents logical responsibilities and interactions. It does not imply that Ollama or SQLite are cloud-hosted services.

## 5. Application Architecture

The Python application is the central control layer of FixNow.

The project is organized into modules according to their responsibilities.

### 5.1. Application Entry Point — `main.py`

The root-level `main.py` provides a single entry point for starting the application.

Responsibilities:

- Import the main Telegram application startup function.
- Invoke the existing startup process.
- Avoid duplicating initialization or background-job configuration.

The file delegates application startup to `app.telegram_bot.main()`.

This allows the system to be started with:

```bash
./.venv/bin/python main.py
```

### 5.2. Telegram Application Controller — `app/telegram_bot.py`

This module manages the customer-facing Telegram interface and coordinates application processing.

Responsibilities:

- Initialize the SQLite database.
- Create the Telegram application.
- Register Telegram command handlers.
- Receive customer text messages.
- Load and update conversation state.
- Invoke the request-processing module.
- Decide whether to ask a clarification question or submit a completed request.
- Build the outgoing n8n payload.
- Add completed requests to the Outbox.
- Send customer-facing responses.
- Schedule recurring background jobs.

The current Telegram application registers:

- `/start` — start or resume a conversation.
- `/cancel` — cancel an unfinished conversation.
- `/chatid` — retrieve the current Telegram chat ID.
- Text message handling — process customer messages.

The controller also schedules:

- The expired conversation checker.
- The Outbox delivery worker.

The module is responsible for application orchestration, not AI inference or direct Google Sheets operations.

### 5.3. AI Processing Module — `app/ai_processor.py`

This module provides the interface between FixNow and the Ollama inference runtime.

Responsibilities:

- Load the system prompt from `app/prompts/request_analysis.txt`.
- Prepare conversation messages.
- Preserve the supported `user` and `assistant` roles.
- Send the conversation to the configured Ollama model.
- Request JSON-formatted output.
- Parse the returned JSON.
- Normalize response field names and null values.
- Validate the resulting data with the `RequestAnalysis` Pydantic model.

AI processing returns structured data rather than performing external business actions.

The module does not independently decide whether to create a Google Sheets record or notify a manager.

### 5.4. Request Processing Module — `app/processor.py`

This module coordinates AI analysis and clarification decisions.

Responsibilities:

- Analyze the complete conversation.
- Construct a relevant clarification question.
- Avoid asking a question that has already been asked.
- Limit clarification attempts.
- Determine whether another clarification question is permitted.
- Return the next application action.

The module returns one of the following logical outcomes:

- `ask_clarification`
- `submit_request`

The clarification limit is currently two questions per conversation.

### 5.5. Business Rules Module — `app/business_rules.py`

This module contains deterministic rules that determine whether a request requires human review.

The rules are applied after AI output has been validated.

Human review is required for conditions including:

- Complaints.
- Potential safety risks.
- Missing or uncertain risk assessment.
- Missing clarification assessment.
- Clarification exhaustion.
- Unresolved or unknown request categories.
- Repair requests without a problem description.
- Missing or low AI confidence.

The current minimum AI confidence threshold is `0.65`.

The business rules module keeps escalation decisions separate from model-generated suggestions.

### 5.6. Data Schemas — `app/schemas.py`

This module defines the expected structure of AI analysis.

The `RequestAnalysis` model includes:

- Customer information.
- Contact information.
- Request category.
- Priority.
- Appliance type.
- Problem description.
- Priority reason.
- Confidence.
- Risk assessment.
- Clarification requirement.
- Clarification question.

Pydantic enforces supported category and priority values, optional field types, and the confidence range.

### 5.7. Configuration Module — `app/config.py`

The configuration module loads deployment-specific environment variables.

Current configuration includes:

- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_MANAGER_CHAT_ID`
- `N8N_WEBHOOK_URL`
- `N8N_WEBHOOK_TOKEN`
- `OLLAMA_MODEL`
- `OLLAMA_HOST`

The manager chat ID is present in Python configuration but is not currently used by the Python notification flow. The manager Telegram destination is configured in the n8n Telegram node.

The module also defines the supported request categories and priority levels.

### 5.8. Storage Module — `app/storage.py`

The storage module provides the SQLite persistence layer.

Responsibilities:

- Create and initialize database tables.
- Maintain conversation records.
- Serialize and deserialize conversation messages.
- Persist request IDs.
- Store clarification counters and timestamps.
- Store the latest AI analysis snapshot.
- Create and retrieve Outbox records.
- Retrieve pending requests.
- Record failed delivery attempts.
- Schedule retry times.
- Mark requests as delivered.
- Remove completed conversations after successful delivery.

Database operations are separated from Telegram handling and AI inference.

### 5.9. Outbox Delivery Module — `app/outbox_delivery.py`

This module manages external delivery of completed requests.

Responsibilities:

- Retrieve pending Outbox records.
- Submit request payloads to the configured n8n production webhook.
- Include the required authentication header.
- Apply an HTTP timeout.
- Detect HTTP and connection failures.
- Record failed attempts.
- Schedule the next retry.
- Mark successful requests as delivered.
- Send the customer delivery confirmation after successful external delivery.

The worker uses HTTPX for asynchronous HTTP communication.

It processes pending records in batches, with a default batch limit of 20.

A failed delivery does not immediately remove the saved request from SQLite.

## 6. AI Processing Architecture

### 6.1. Model Runtime

Ollama provides the local inference environment.

The configured model is accessed through the Ollama Python client using:

- `OLLAMA_HOST`
- `OLLAMA_MODEL`

The default model setting in the current configuration is `qwen3.5:2b-q4_K_M`.

The model is not embedded into the FixNow source code. The required model must be available in the Ollama runtime before the application can perform AI analysis.

### 6.2. Prompt Management

AI instructions are stored separately from application logic:

`app/prompts/request_analysis.txt`

This separation allows the analysis behavior to be maintained without changing the Python orchestration code.

### 6.3. AI Processing Sequence

```mermaid
sequenceDiagram
    participant BOT as Telegram Controller
    participant PROC as Request Processor
    participant AI as AI Processor
    participant OLLAMA as Ollama
    participant SCHEMA as Pydantic
    participant RULES as Business Rules

    BOT->>PROC: Full conversation + clarification count
    PROC->>AI: Analyze conversation
    AI->>OLLAMA: System prompt + conversation
    OLLAMA-->>AI: JSON response
    AI->>AI: Parse and normalize JSON
    AI->>SCHEMA: Validate RequestAnalysis
    SCHEMA-->>AI: Validated analysis
    AI-->>PROC: Structured analysis
    PROC->>RULES: Evaluate human review conditions
    RULES-->>PROC: Review decision
    PROC-->>BOT: Next action and analysis
```

### 6.4. AI Responsibility Boundaries

The language model is responsible for:

- Understanding customer intent.
- Extracting available information.
- Classifying the request.
- Suggesting preliminary priority.
- Identifying potential risks.
- Determining whether additional information is needed.
- Suggesting a clarification question.

The Python application is responsible for:

- Validating the response.
- Enforcing supported values.
- Enforcing clarification limits.
- Determining the final human-review requirement.
- Managing request IDs.
- Managing conversation persistence.
- Controlling external delivery.

This separation reduces the risk of treating a language model response as a trusted business operation.

## 7. Data Architecture

FixNow uses SQLite for application persistence and Google Sheets for the shared operational request register.

These storage systems have separate responsibilities.

### 7.1. SQLite Database

The database is stored locally in:

`data/fixnow.db`

The current implementation contains two primary entities:

1. `conversations`
2. `outbox`

#### Conversations

The conversations table stores active customer interactions.

Important attributes:

| Attribute | Purpose |
|---|---|
| `telegram_user_id` | Primary identifier for the Telegram user. |
| `chat_id` | Telegram chat identifier. |
| `request_id` | Stable request identifier. |
| `messages_json` | Serialized conversation messages. |
| `clarification_count` | Current clarification question count. |
| `created_at` | Conversation creation timestamp. |
| `updated_at` | Last modification timestamp. |
| `last_question_at` | Latest clarification question timestamp. |
| `last_analysis_json` | Serialized snapshot of the latest validated AI analysis. |

#### Outbox

The Outbox table stores completed requests waiting for delivery or already delivered.

Important attributes:

| Attribute | Purpose |
|---|---|
| `request_id` | Primary request identifier. |
| `telegram_user_id` | Customer Telegram user ID. |
| `chat_id` | Customer chat identifier. |
| `payload_json` | Serialized external request payload. |
| `customer_message` | Customer confirmation text to send after delivery. |
| `status` | Delivery state. |
| `attempt_count` | Failed delivery attempt count. |
| `next_attempt_at` | Scheduled next retry time. |
| `last_error` | Most recent delivery error. |
| `created_at` | Outbox record creation time. |
| `updated_at` | Last update time. |
| `delivered_at` | Successful delivery timestamp. |

The current Outbox states are:

- `pending`
- `delivered`

The Outbox is a technical delivery mechanism, not a complete customer request lifecycle database.

### 7.2. Google Sheets Request Register

Google Sheets serves as the shared operational register for accepted requests.

The current worksheet contains the following columns:

1. Date
2. Customer
3. Contact
4. Category
5. Priority
6. Appliance
7. Problem
8. Human Review
9. Status
10. Telegram User ID
11. Request ID

Newly appended records receive the initial business status `New`.

The Google Sheets register is separate from local SQLite persistence. It is intended to make requests accessible to the service team without requiring direct access to the application database.

### 7.3. Request Identification

A stable UUID-based request ID connects the conversation, Outbox entry, webhook payload, and Google Sheets row.

The same identifier is preserved throughout the request lifecycle.

It is used for:

- Conversation correlation.
- Outbox uniqueness.
- Delivery logging.
- Duplicate lookup in n8n.
- External record correlation.

## 8. Outbound Delivery Architecture

### 8.1. Transactional Outbox Pattern

FixNow uses a persistent Outbox approach to reduce the risk of losing completed requests during temporary external service failures.

The sequence is:

1. The Python application finishes request processing.
2. The completed payload is serialized.
3. The application saves the payload in SQLite.
4. The Outbox worker retrieves eligible pending requests.
5. The worker sends the payload to the n8n production webhook.
6. A successful HTTP response allows the request to be marked delivered.
7. The completed conversation is removed from SQLite.
8. The customer receives the delivery confirmation.

The request is saved locally before external delivery is attempted.

This protects completed request payloads from ordinary transient webhook and network failures.

### 8.2. Retry Scheduling

The current retry delays are:

| Failed Attempt | Delay |
|---|---:|
| 1 | 1 minute |
| 2 | 5 minutes |
| 3 | 15 minutes |
| 4 | 30 minutes |
| 5 | 60 minutes |
| 6 | 180 minutes |
| 7 and subsequent attempts | 360 minutes |

The worker runs periodically as a Telegram JobQueue task.

The current batch limit is 20 pending records per execution.

### 8.3. Delivery Guarantees and Limitations

The Outbox provides persistent retry behavior, but the current implementation should not be described as a fully distributed exactly-once delivery system.

Its practical behavior is based on:

- Persistent local request storage.
- Stable request identifiers.
- Repeated webhook submissions after failures.
- Duplicate detection in the n8n workflow.

The current worker treats an HTTP success response as delivery success. It does not independently verify the response JSON status.

The current deployment assumes a single application instance. There is no distributed worker lease or multi-instance coordination mechanism.

A delivery response and a manager notification are also separate outcomes. A successfully registered request does not prove that the manager Telegram message was delivered.

## 9. n8n Workflow Architecture

### 9.1. Workflow Responsibility

n8n is responsible for external workflow integration after Python submits a completed request.

It does not receive customer messages directly from Telegram and does not perform Ollama inference in the current architecture.

The current exported workflow is:

`workflows/FixNow - Save Requests.json`

### 9.2. Workflow Entry Point

The workflow starts with the `Receive Request` Webhook node.

Current endpoint path:

`fixnow-save-requests`

Method:

`POST`

Authentication:

`Header Auth`

Header name:

`X-FixNow-Token`

The workflow responds through dedicated Respond to Webhook nodes.

### 9.3. Workflow Node Responsibilities

| Node | Responsibility |
|---|---|
| Receive Request | Receives an authenticated JSON request from Python. |
| Has Required Fields | Checks that request category is not empty and human-review field exists. |
| Respond Invalid | Returns HTTP 400 when the minimum conditions are not satisfied. |
| Get row(s) in sheet | Looks up the incoming request ID in Google Sheets. |
| If | Determines whether the request ID already exists. |
| Respond to Webhook | Returns `already_saved` for an existing request. |
| Append to FixNow Requests | Appends a new request to the Google Sheets worksheet. |
| Respond Saved | Returns `saved` after successful append. |
| Human Review Required? | Evaluates the human-review flag. |
| Notify Manager | Sends a Telegram notification when human review is required. |

### 9.4. Workflow Logic

```mermaid
flowchart TD
    A["Receive Request"] --> B{"Has Required Fields?"}
    B -->|"No"| C["Respond Invalid - HTTP 400"]
    B -->|"Yes"| D["Get row(s) in Google Sheets"]
    D --> E{"Request ID Exists?"}
    E -->|"Yes"| F["Respond already_saved - HTTP 200"]
    E -->|"No"| G["Append to FixNow Requests"]
    G --> H["Respond Saved - HTTP 200"]
    G --> I{"Human Review Required?"}
    I -->|"Yes"| J["Notify Manager via Telegram"]
    I -->|"No"| K["No Manager Notification"]
```

The response and manager notification are separate branches following the append operation. The webhook success response confirms the request registration operation, not guaranteed notification delivery.

### 9.5. Required Field Validation

The current `Has Required Fields` node checks:

- `request_category` is not empty.
- `human_review_required` exists.

This is the minimum validation configured in the existing workflow.

It is not a comprehensive schema validation for every payload field. Pydantic validation is performed earlier in the Python application.

### 9.6. Duplicate Detection

The workflow retrieves rows from Google Sheets using the incoming `request_id`.

When the request already exists:

- No additional row is appended.
- The workflow returns HTTP 200.
- The response body contains `{"status":"already_saved"}`.

When the request does not exist:

- The workflow continues to the append operation.
- A new request record is created.
- The workflow returns `{"status":"saved"}` with HTTP 200.

The current spreadsheet header and workflow mapping use `Request ID ` with a trailing space. This must remain consistent unless deliberately normalized in both places.

### 9.7. Manager Notification

After a new request is appended, the workflow evaluates `human_review_required`.

When the value is true, the `Notify Manager` Telegram node sends a message containing the customer and request details.

The manager chat destination and Telegram credentials are configured in n8n.

Routine requests are not intended to trigger a manager notification.

## 10. Background Job Architecture

The Telegram application uses its JobQueue to execute recurring tasks.

### 10.1. Expired Conversation Checker

Function:

`check_expired_conversations`

Module:

`app/telegram_bot.py`

Schedule:

- Interval: 300 seconds.
- Initial execution: after 300 seconds.

Responsibilities:

- Find unanswered clarification conversations.
- Check whether the clarification period exceeds 24 hours.
- Reload and validate current conversation state.
- Recover the latest analysis snapshot when available.
- Flag the request for human review.
- Save the completed payload to the Outbox.

### 10.2. Outbox Delivery Worker

Function:

`process_pending_outbox`

Module:

`app/outbox_delivery.py`

Schedule:

- Interval: 60 seconds.
- Initial execution: after 10 seconds.

Responsibilities:

- Retrieve eligible pending requests.
- Submit requests to the production n8n webhook.
- Record failures.
- Schedule retries.
- Mark successful deliveries.
- Send customer delivery confirmations.

### 10.3. Scheduling Dependency

Both background jobs run as part of the Telegram application process.

They do not operate as independent services.

If the Python application stops, Telegram polling and both scheduled tasks stop as well.

## 11. Integration Architecture

### 11.1. Telegram and Python

The Python application uses the Telegram Bot API through `python-telegram-bot`.

The application receives customer updates through polling.

It sends:

- Welcome messages.
- Clarification questions.
- Cancellation confirmations.
- Request queue acknowledgements.
- Delivery confirmations.

The application also exposes the `/chatid` command for operational configuration support.

### 11.2. Python and Ollama

The AI processor communicates with the configured Ollama host through the Ollama Python client.

The model receives:

- A system prompt.
- The full conversation history.

The AI response is returned in JSON format and validated by the application.

The Ollama service must be available before AI request processing can succeed.

### 11.3. Python and SQLite

The application accesses SQLite through the storage module.

SQLite provides local persistence for:

- Active conversations.
- Clarification state.
- AI analysis snapshots.
- Outbox requests.
- Delivery attempts and timestamps.

Database work is separated from Telegram and AI application logic.

### 11.4. Python and n8n

The Outbox worker uses HTTPX to send JSON payloads to the production webhook.

The request includes:

- HTTP POST.
- JSON request body.
- `X-FixNow-Token` authentication header.
- A finite request timeout.

n8n returns a response indicating whether the request was newly saved, already present, or rejected by the workflow's minimum validation.

### 11.5. n8n and Google Sheets

n8n uses the Google Sheets integration to:

- Search for an existing request ID.
- Append a new request when no matching identifier exists.
- Return the appropriate webhook response.

Google Sheets authentication and document configuration are maintained within n8n.

### 11.6. n8n and Manager Telegram

The n8n Telegram node uses its configured Telegram credentials and manager chat destination.

It sends a manager notification only when the request is flagged for human review.

This is an external workflow integration and is not implemented as a direct Python message-sending operation.

## 12. Error Handling Architecture

FixNow handles failures at its major integration boundaries.

| Component | Potential Failure | Current Handling |
|---|---|---|
| Telegram customer interface | Telegram API or message delivery failure | Application error handling and logging. |
| Ollama | Local model runtime unavailable | Processing error is raised and handled by the application. |
| AI response | Invalid JSON or schema mismatch | Response rejected during parsing and Pydantic validation. |
| Business rules | Missing or uncertain analysis fields | Human review is required according to deterministic rules. |
| SQLite | Persistence or database access error | Application-level exception handling; database availability is required. |
| Outbox | HTTP or connection failure | Error stored, request remains pending, retry scheduled. |
| n8n | Invalid request payload | Workflow returns HTTP 400 for failed minimum validation. |
| Google Sheets | Search or append operation failure | Workflow execution failure; external registration must be investigated. |
| Manager Telegram | Notification failure | Failure is visible in n8n execution history; no separate durable notification retry queue currently exists. |
| Customer confirmation | Telegram send failure after successful delivery | Error is logged without reversing delivered status. |

The design aims to prevent completed requests from being silently discarded during ordinary external delivery failures.

Some failure conditions, particularly local AI processing and manager notification delivery, still require operational monitoring and future hardening.

## 13. Security Architecture

### 13.1. Application Secrets

Sensitive values are supplied through environment configuration.

The application must not store active credentials in committed source files.

### 13.2. Webhook Authentication

The n8n webhook uses Header Auth.

Python provides the configured secret through the `X-FixNow-Token` header.

The secret must be maintained as an n8n credential and in the deployment environment.

### 13.3. Telegram Credentials

The customer bot token is stored in environment configuration.

The manager notification integration uses Telegram credentials maintained in n8n.

### 13.4. Customer Data

The system processes personal and business-sensitive information, including:

- Customer names.
- Contact information.
- Telegram user identifiers.
- Appliance problem descriptions.
- Conversation messages.

Access to the SQLite database and Google Sheets register must be restricted to authorized personnel.

The current SQLite database does not provide application-level encryption at rest. Host-level access controls and appropriate storage protection are therefore important deployment requirements.

### 13.5. Public Repository Protection

The following must not be included in a public source repository:

- `.env` files.
- Telegram bot tokens.
- n8n webhook secrets.
- SQLite databases containing real customer information.
- Private credentials or service exports containing active secrets.

The repository should include a sanitized `.env.example` instead.

## 14. Deployment Architecture

### 14.1. Current Development and Pilot Environment

The current implementation uses:

- A host machine running Python.
- A local virtual environment.
- Ollama running on the local host.
- A locally stored SQLite database.
- Telegram Bot API access.
- n8n Cloud.
- Google Sheets.
- Telegram manager notifications through n8n.

The Python application must remain active to receive customer messages and execute scheduled tasks.

### 14.2. Client Deployment Model

For a client deployment, the following components must be configured:

1. Python runtime and application dependencies.
2. FixNow source code and local configuration.
3. Ollama runtime.
4. The selected AI model.
5. Telegram bot credentials.
6. SQLite storage directory and write permissions.
7. n8n workflow import and activation.
8. Header authentication credentials.
9. Google Sheets destination and column mapping.
10. Manager Telegram credentials and destination.
11. Monitoring and operational procedures.

The deployment host must remain available for the application to receive and process requests.

### 14.3. Environment Configuration

Deployment-specific settings are controlled through environment variables.

The current variables are:

| Variable | Responsibility |
|---|---|
| `TELEGRAM_BOT_TOKEN` | Customer-facing Telegram bot. |
| `TELEGRAM_MANAGER_CHAT_ID` | Manager chat configuration value present in the Python configuration. |
| `N8N_WEBHOOK_URL` | Production n8n webhook endpoint. |
| `N8N_WEBHOOK_TOKEN` | Webhook authentication secret. |
| `OLLAMA_MODEL` | Selected Ollama model. |
| `OLLAMA_HOST` | Ollama service address. |

The manager notification destination is currently configured in the n8n Telegram node rather than read from the Python `TELEGRAM_MANAGER_CHAT_ID` setting.

### 14.4. Operational Constraints

The current deployment assumes:

- A single active Python application instance.
- A single configured business environment.
- A reachable Ollama runtime.
- A writable SQLite database location.
- A reachable n8n production webhook.
- Valid Telegram and Google Sheets integrations.

High availability, automatic failover, multi-instance worker coordination, and distributed deployment are not implemented in the current MVP.

## 15. Architecture Limitations

The current architecture has the following known limitations:

1. Telegram is the only implemented customer messaging interface.
2. AI inference depends on the configured Ollama model and available host resources.
3. A durable queue for failed AI processing is not implemented.
4. The current Outbox does not include distributed worker leasing.
5. HTTP success is treated as delivery success without independent validation of the JSON response status.
6. Manager notification has no separate persistent retry mechanism.
7. Google Sheets is the operational request register, not a full relational business database.
8. The application does not implement a manager dashboard or complete request lifecycle management.
9. The current deployment model is designed around one active application instance.
10. The system has not been validated through formal load testing or high-availability testing.

These limitations define the scope of the current MVP and should be considered during client deployment planning.

## 16. Future Architecture Evolution

Potential future architecture enhancements include:

- A dedicated relational database for operational request management.
- Centralized monitoring and structured logging.
- A persistent notification recovery mechanism.
- Distributed worker coordination.
- Additional communication channels.
- CRM and field-service management integrations.
- Manager-facing web dashboard.
- Appointment and technician scheduling.
- Multi-tenant application architecture.
- Hosted AI inference or configurable external model providers.
- Automated performance and reliability testing.

Such enhancements should be introduced based on verified business requirements and should not be represented as existing functionality.

---

**Document:** FixNow System Architecture Document
**Version:** 1.1
**Status:** Implementation-Aligned Architecture Specification
**Architecture:** Modular Python Application with Local AI Processing and Cloud Workflow Integration
**Product:** FixNow — AI-Powered Appliance Repair Request Management System

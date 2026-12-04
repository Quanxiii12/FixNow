# FixNow
### AI-Powered Appliance Repair Request Management System

**An AI-assisted customer intake and workflow automation solution for appliance repair businesses.**

FixNow transforms unstructured customer inquiries into structured service requests using conversational AI, deterministic business rules, persistent data storage, and automated business-process integration.

It helps appliance repair teams organize incoming requests, collect missing information, identify cases requiring human attention, and maintain a centralized request register.

*- **Product:** FixNow
- **Version:** 1.1
- **Product Status:** Working, integration-tested MVP
- **Architecture:** Python Application + Local AI + SQLite + n8n Cloud
**Target Industry:** Appliance Repair and Maintenance Services

---

## 1. Product Overview

Appliance repair businesses receive customer inquiries containing different levels of detail. Some customers clearly describe a malfunction, while others provide incomplete information, ask about pricing, request repair updates, or report a complaint.

Handling every inquiry manually can create repetitive administrative work and inconsistent request records.

FixNow addresses this initial service-intake problem.

Customers communicate with a Telegram bot using natural language. The system analyzes their messages with a locally hosted AI model, extracts relevant information, asks clarification questions when necessary, and determines whether the request requires human review.

Once a request is ready, FixNow stores it locally and transfers it through an authenticated automation workflow into Google Sheets. Requests requiring additional attention trigger a notification to the configured service manager.

The result is a structured intake and routing process that connects customer conversations with the service team's operational workflow.

## 2. Business Value

FixNow is designed to help appliance repair businesses:

- Standardize the initial customer request intake process.
- Reduce repetitive manual extraction of customer and appliance information.
- Identify the type and preliminary priority of incoming requests.
- Collect missing information through conversational clarification.
- Route complaints, uncertain cases, and potential risks for human review.
- Maintain a centralized register of incoming service requests.
- Reduce duplicate request records.
- Preserve completed requests during temporary integration failures.
- Connect customer communication with existing business tools.

FixNow focuses on the intake and initial routing stage. Repair decisions, appointment scheduling, service quotations, and actual repair operations remain under the control of the business team.

## 3. Key Features

### AI-Powered Request Analysis

The system uses a locally hosted Ollama language model to interpret customer conversations and extract structured request information.

Supported request categories:

- Repair Request
- Repair Status
- Pricing Inquiry
- General Inquiry
- Complaint
- Other / Unknown

The AI analysis can identify:

- Customer name and contact information.
- Appliance type.
- Problem description.
- Preliminary request priority.
- Priority reasoning.
- Potential safety risks.
- Missing information.
- Need for clarification.

Structured responses are validated with Pydantic before the application uses them.

### Conversational Clarification

FixNow can ask relevant follow-up questions when important request information is missing.

The system:

- Maintains the full conversation context.
- Preserves the same request ID throughout the conversation.
- Stores clarification state in SQLite.
- Limits clarification to two questions per conversation.
- Routes unresolved requests for human review.

### Deterministic Business Rules

AI-generated information does not independently control business-critical actions.

Python business rules evaluate the validated AI result and determine whether human review is required.

Review conditions include:

- Customer complaints.
- Potential safety risks.
- Missing or uncertain risk assessments.
- Low or missing AI confidence.
- Unresolved clarification.
- Unknown request categories.
- Repair requests without a problem description.

The current minimum AI confidence threshold is 0.65.

### Persistent Conversation Storage

SQLite provides application-side persistence for:

- Customer conversation history.
- Telegram user and chat identifiers.
- Stable request IDs.
- Clarification counters.
- Clarification timestamps.
- Latest validated AI analysis snapshots.

Conversation state survives ordinary application restarts.

### Reliable Outbox Delivery

Completed requests are saved locally before external delivery is attempted.

The Outbox mechanism provides:

- Persistent request payload storage.
- Duplicate enqueue prevention.
- Pending delivery tracking.
- Failed attempt recording.
- Scheduled retries.
- Delivery timestamps.
- Customer notification after successful webhook delivery.

Current retry delays:

| Failed Attempt | Retry Delay |
|---|---:|
| 1 | 1 minute |
| 2 | 5 minutes |
| 3 | 15 minutes |
| 4 | 30 minutes |
| 5 | 60 minutes |
| 6 | 180 minutes |
| 7 and subsequent attempts | 360 minutes |

This design reduces the risk of losing completed requests during temporary network or webhook failures.

### Automated Workflow Integration

n8n Cloud handles the external request registration process.

The workflow:

1. Receives an authenticated request.
2. Checks minimum required fields.
3. Searches Google Sheets for an existing request ID.
4. Prevents duplicate request registration.
5. Appends new requests to the operational register.
6. Returns a delivery response.
7. Notifies the manager when human review is required.

### Centralized Request Register

Google Sheets serves as the shared operational request register.

Each new record contains:

| Field | Description |
|---|---|
| Date | Request registration date |
| Customer | Customer name |
| Contact | Contact information |
| Category | Request classification |
| Priority | Preliminary priority |
| Appliance | Appliance type |
| Problem | Problem description |
| Human Review | Human-review requirement |
| Status | Initial status: New |
| Telegram User ID | Telegram user identifier |
| Request ID | Unique request identifier |

## 4. How It Works

The system separates conversational AI processing from external workflow automation.

```mermaid
flowchart TD
    A["Customer"] --> B["Telegram Bot"]

    subgraph APP["FixNow Python Application"]
        C["Conversation Management"]
        D["Ollama AI Analysis"]
        E["Pydantic Validation"]
        F["Deterministic Business Rules"]
        G[("SQLite")]
        H["Persistent Outbox"]

        C --> D
        D --> E
        E --> F
        C <--> G
        F --> G
        F --> H
        H <--> G
    end

    B --> C

    subgraph CLOUD["Cloud Workflow"]
        I["Authenticated n8n Webhook"]
        J["Required Field Validation"]
        K["Duplicate Detection"]
        L[("Google Sheets")]
        M{"Human Review Required?"}
        N["Manager Telegram Notification"]

        I --> J
        J --> K
        K --> L
        L --> M
        M -->|"Yes"| N
    end

    H -->|"HTTPS + Header Auth"| I
```

### Request Lifecycle

**1. Customer Interaction**

The customer sends a message through Telegram.

**2. AI Analysis**

The Python application sends the conversation to the configured Ollama model.

**3. Validation and Business Logic**

The response is normalized, validated, and evaluated by deterministic business rules.

**4. Clarification or Submission**

The bot asks a follow-up question or prepares the completed request.

**5. Persistent Storage**

The completed payload is saved in SQLite Outbox before external delivery.

**6. External Delivery**

The Outbox worker sends the request to the authenticated n8n production webhook.

**7. Request Registration**

n8n validates the request, checks for duplicates, and appends a new row to Google Sheets.

**8. Human Review**

If required, the workflow sends a Telegram notification to the configured manager.

**9. Customer Confirmation**

After successful webhook delivery, the application marks the request as delivered and sends the customer a confirmation.

## 5. Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core application logic and orchestration |
| Telegram Bot API | Customer communication |
| python-telegram-bot | Telegram bot framework and scheduled jobs |
| Ollama | Local AI inference runtime |
| Qwen | Language model for request analysis |
| Pydantic | Structured output validation |
| SQLite | Conversation and Outbox persistence |
| HTTPX | Asynchronous webhook delivery |
| n8n Cloud | Workflow automation and integrations |
| Google Sheets | Operational request register |
| python-dotenv | Environment configuration |
| PyCharm | Development environment |

## 6. Project Architecture

The project follows a modular Python architecture.

```text
FixNow/
│
├── app/
│   ├── prompts/
│   │   └── request_analysis.txt
│   │
│   ├── ai_processor.py
│   ├── business_rules.py
│   ├── config.py
│   ├── outbox_delivery.py
│   ├── processor.py
│   ├── schemas.py
│   ├── storage.py
│   └── telegram_bot.py
│
├── data/
│
├── docs/
│   ├── 01_business_requirements.md
│   ├── 02_functional_requirements.md
│   ├── 03_system_architecture.md
│   ├── 04_workflow_design.md
│   └── 05_test_cases.md
│
├── screenshots/
│
├── tests/
│
├── workflows/
│   └── FixNow - Save Requests.json
│
├── .env.example
├── .gitignore
├── main.py
└── requirements.txt
```

### Core Python Modules

| Module | Responsibility |
|---|---|
| `main.py` | Main application entry point |
| `telegram_bot.py` | Telegram interaction and application orchestration |
| `ai_processor.py` | Ollama communication and structured AI analysis |
| `processor.py` | Request processing and clarification logic |
| `business_rules.py` | Deterministic escalation and review rules |
| `schemas.py` | Pydantic data models and validation |
| `storage.py` | SQLite persistence and Outbox storage |
| `outbox_delivery.py` | External delivery and retry handling |
| `config.py` | Environment-based configuration |

## 7. Getting Started

### 7.1. Prerequisites

Before running FixNow, prepare:

- Python 3.14.7 or a compatible Python environment.
- Telegram bot credentials.
- Ollama installed and running.
- The configured Qwen model available in Ollama.
- An n8n Cloud account or compatible n8n deployment.
- A Google Sheets document for request registration.
- A Telegram manager chat for review notifications.

The current development environment has been tested on macOS with an Apple M2 processor and Python 3.14.7. Other operating systems and hardware configurations require separate verification.

### 7.2. Clone the Repository

```bash
git clone <YOUR_REPOSITORY_URL>
cd FixNow
```

Replace the placeholder with the actual repository URL after the project is published.

### 7.3. Create a Virtual Environment

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 7.4. Install Dependencies

```bash
pip install -r requirements.txt
```

### 7.5. Configure Ollama

Start the Ollama service and download the configured model.

The current default model is:

```text
qwen3.5:2b-q4_K_M
```

Download it using:

```bash
ollama pull qwen3.5:2b-q4_K_M
```

Verify that the model is available:

```bash
ollama list
```

The configured Ollama endpoint defaults to:

```text
http://localhost:11434
```

### 7.6. Configure Environment Variables

Create your local environment file:

```bash
cp .env.example .env
```

Open `.env` and configure the required values:

```env
TELEGRAM_BOT_TOKEN=your_telegram_bot_token

N8N_WEBHOOK_URL=https://your-instance.app.n8n.cloud/webhook/fixnow-save-requests
N8N_WEBHOOK_TOKEN=your_header_auth_secret

OLLAMA_MODEL=qwen3.5:2b-q4_K_M
OLLAMA_HOST=http://localhost:11434
```

Use credentials generated for your own environment.

Never commit the actual `.env` file to Git.

The manager Telegram destination and Telegram credentials for the manager notification are configured in the n8n workflow. The `TELEGRAM_MANAGER_CHAT_ID` variable exists in the current Python configuration but is not currently used by the Python notification flow.

### 7.7. Configure n8n

Import the exported workflow:

`workflows/FixNow - Save Requests.json`

Then configure:

1. The Header Auth credential using the header name `X-FixNow-Token`.
2. The Google Sheets credential and destination document.
3. The `Requests` worksheet and its expected column mapping.
4. The Telegram credentials for manager notifications.
5. The manager chat destination.
6. The production webhook configuration.

The workflow must use the same authentication secret as the Python `.env` file.

Activate or publish the production workflow before using its production webhook URL.

The Google Sheets `Request ID ` column currently contains a trailing space. Preserve this exact column name unless the lookup, IF condition, append mapping, and sheet header are updated together.

### 7.8. Start FixNow

After completing the required configuration, run:

```bash
./.venv/bin/python main.py
```

On Windows, use the equivalent virtual-environment Python interpreter.

The application initializes the SQLite database, registers Telegram handlers, schedules the expired-conversation checker and Outbox worker, and starts Telegram polling.

Keep the application running while processing customer requests.

Only one active application instance should be used with the current local SQLite and polling deployment model.

## 8. Telegram Bot Commands

| Command | Description |
|---|---|
| `/start` | Start or resume a customer conversation |
| `/cancel` | Cancel an unfinished conversation |
| `/chatid` | Retrieve the current Telegram chat ID |

Customers can send regular text messages describing appliance problems or asking service-related questions.

## 9. Testing and Verification

FixNow has undergone manual scenario testing, targeted component testing, and production integration verification.

Verified areas include:

- Telegram request intake.
- AI-assisted request analysis.
- Clarification dialogue.
- Conditional human-review routing.
- SQLite conversation persistence.
- Outbox request persistence.
- Successful webhook delivery.
- Failed delivery handling and retry scheduling.
- Production webhook authentication.
- Google Sheets registration.
- Duplicate request protection.
- Conditional manager notifications.
- Customer delivery confirmations.

A real production request was successfully delivered through the published n8n workflow, registered in Google Sheets, and confirmed to the customer through Telegram.

Production duplicate protection was also verified using an existing request ID. The webhook returned:

```json
{
  "status": "already_saved"
}
```

The isolated Outbox component tests verified successful delivery and failure recovery behavior.

Not all edge cases have been independently tested. The project documentation records known testing gaps, including isolated Ollama outage testing, manager-notification failure recovery, full restart recovery testing, and formal load and security testing.

For detailed test scenarios and recorded results, see:

`docs/05_test_cases.md`

## 10. Security and Data Handling

FixNow processes customer information such as names, contact details, Telegram identifiers, and appliance problem descriptions.

Security considerations:

- Store credentials in local environment configuration.
- Do not commit `.env` files.
- Keep webhook authentication secrets private.
- Restrict access to the SQLite database and Google Sheets register.
- Protect n8n credentials and workflow configuration.
- Do not include real customer data in public screenshots or demonstration material.

The AI inference runtime is locally hosted in the current setup, but completed request payloads are transmitted to n8n Cloud and stored in Google Sheets. Deployment owners must consider their data protection and retention requirements when configuring the system.

## 11. Current Product Scope and Limitations

FixNow is a working MVP designed for a single configured appliance repair business.

The current implementation includes:

- Telegram-based text intake.
- Local AI request analysis.
- Structured data extraction.
- Clarification dialogue.
- Deterministic human-review rules.
- SQLite conversation persistence.
- Persistent Outbox delivery.
- Authenticated n8n integration.
- Google Sheets request registration.
- Duplicate request protection.
- Conditional manager Telegram notifications.

The following capabilities are not currently implemented:

- Multi-tenant SaaS account management.
- Web-based administration dashboard.
- Full CRM functionality.
- Appointment scheduling.
- Technician assignment and dispatch.
- Payment processing or invoicing.
- Manager status updates through Telegram buttons.
- Voice, image, and video analysis.
- Dedicated persistent retry queues for manager and customer notification failures.
- High-availability or multi-instance coordination.

The current system is designed for controlled client deployment after environment-specific configuration and acceptance testing. It is not presented as an already established multi-customer hosted SaaS service.

## 12. Commercial Adaptability

FixNow is structured to support adaptation for an individual service business.

Potential configuration and customization areas include:

- Business-specific request categories.
- Priority and escalation rules.
- AI prompt and extraction behavior.
- Telegram customer messaging.
- Manager notification content and destinations.
- Google Sheets structure and field mapping.
- n8n workflow integrations.
- Deployment environment and local AI model selection.

Additional CRM, scheduling, reporting, and messaging integrations can be developed based on client requirements.

Commercial deployment requires configuration, testing, and agreement on the client's infrastructure, operational procedures, and data handling requirements.

## 13. Documentation

The `docs/` directory contains the product's technical and business documentation.

| Document | Description |
|---|---|
| Business Requirements Document | Business objectives, users, scope, value, and constraints |
| Functional Requirements Document | Detailed system behavior and functional requirements |
| System Architecture Document | Component architecture, data flow, and technology responsibilities |
| Workflow Design Document | n8n workflow nodes, branches, integrations, and responses |
| Test Plan and Execution Report | Test scenarios, verification status, and known gaps |

## 14. Future Development Opportunities

Potential future extensions include:

- Manager request lifecycle management.
- CRM and field-service platform integrations.
- Appointment scheduling and technician assignment.
- Voice and image-based customer intake.
- Analytics and operational dashboards.
- Additional communication channels.
- Advanced monitoring and notification recovery.
- Multi-business deployment architecture.

Future development should be based on actual business needs and validated client requirements.

## 15. Project Positioning

FixNow demonstrates the design and implementation of an AI-assisted business automation solution that combines conversational interfaces, local language model inference, structured data validation, persistent storage, reliable integration patterns, and cloud-based workflow automation.

The project focuses on solving a practical operational problem rather than demonstrating an isolated AI capability.

It illustrates how AI can be integrated into a controlled business process where deterministic application logic, data persistence, and human oversight remain essential.

## 16. Screenshots & Demonstration

The following screenshots demonstrate the FixNow workflow, customer interaction, manager notifications, and request storage.

### 1. System Workflow

The n8n workflow handles incoming requests, validates required fields, prevents duplicate submissions, stores requests, and routes manager notifications.

![FixNow System Workflow](docs/screenshots/01-workflow.jpg)

### 2. Telegram Bot Interaction

The customer communicates with the FixNow Telegram bot, describes the appliance problem, and receives confirmation after submitting the request.

![FixNow Telegram Bot Interaction](docs/screenshots/02-telegram-chat.jpg)

### 3. Manager Notifications

When a request requires human review, the manager receives a Telegram notification containing the customer's details and structured repair information.

![FixNow Manager Notifications](docs/screenshots/03-manager-alerts.jpg)

### 4. Google Sheets — Request Storage

Validated requests are automatically added to the Google Sheets register, including category, priority, appliance details, and review status.

![FixNow Google Sheets Request Register](docs/screenshots/04-google-sheets.jpg)
---

**FixNow**
*Turning appliance repair inquiries into structured, actionable service requests.*

# FixNow — Installation and Deployment Guide

**Document Version:** 1.0
**Document Status:** Client Deployment Guide
**Product:** FixNow — AI-Powered Appliance Repair Request Management System
**Deployment Model:** Single-Business Application Deployment
**Last Updated:** December 2, 2026

---

## 1. Introduction

This document describes how to install, configure, and start FixNow in a new environment.

FixNow is an AI-powered appliance repair request intake system built with Python, Telegram, Ollama, SQLite, n8n Cloud, and Google Sheets.

The installation process prepares the following components:

- Python application and dependencies.
- Telegram customer-facing bot.
- Local Ollama inference runtime and selected language model.
- SQLite database.
- n8n workflow and its external credentials.
- Google Sheets request register.
- Telegram manager notification integration.

The guide is intended for technical users responsible for setting up and maintaining a FixNow deployment.

The current MVP uses a single configured business environment. Each new deployment requires its own credentials, workflow configuration, spreadsheet, and operational testing.

## 2. Deployment Architecture

The deployment consists of two environments.

### 2.1. Application Host

The application host runs:

- FixNow Python application.
- Telegram polling process.
- Ollama service and selected AI model.
- Local SQLite database.
- Outbox delivery worker.
- Expired conversation checker.

The application host must remain available while FixNow is processing customer requests.

### 2.2. Cloud Services

The cloud environment provides:

- Telegram Bot API access.
- n8n workflow automation.
- Google Sheets request storage.
- Telegram manager notifications through n8n.

The Python application connects to n8n through an authenticated HTTPS webhook.

## 3. System Requirements

### 3.1. Software Requirements

| Component           | Requirement                                                |
| ------------------- | ---------------------------------------------------------- |
| Operating System    | macOS or Linux for the primary deployment procedure        |
| Python              | Python 3.14.7 used in the verified development environment |
| Package Manager     | pip                                                        |
| Virtual Environment | Python `venv`                                              |
| AI Runtime          | Ollama                                                     |
| AI Model            | Configured Qwen model                                      |
| Messaging           | Telegram Bot API                                           |
| Database            | SQLite                                                     |
| Workflow Platform   | n8n Cloud or a compatible n8n deployment                   |
| Request Storage     | Google Sheets                                              |
| Network             | Internet access for Telegram and n8n integration           |

The project was developed and verified in a macOS environment using an Apple M2 processor and Python 3.14.7.

Other operating systems, hardware configurations, and Python versions should be validated before deployment.

### 3.2. Hardware Considerations

Ollama model inference uses the host machine's available computing resources.

Actual inference performance depends on:

- Model size and quantization.
- Available memory.
- CPU and GPU capabilities.
- Conversation length.
- Concurrent system workload.

The default configured model is a relatively small Qwen model, but the selected hardware should be validated against the expected workload.

No formal minimum hardware or throughput guarantee has been established.

### 3.3. Required Accounts and Services

Before installation, prepare:

1. A Telegram account for bot administration.
2. A Telegram bot token.
3. A Telegram group or chat for manager notifications.
4. An n8n Cloud account or accessible n8n installation.
5. A Google account with permission to create and manage a spreadsheet.
6. Ollama installed on the application host.

## 4. Prepare the Installation Environment

### 4.1. Obtain the FixNow Project

Obtain the FixNow source code from the approved project repository or deployment archive.

Extract the project into the desired installation directory.

Example:

```bash
cd ~/Projects
```

If the project has been cloned from Git:

```bash
git clone <REPOSITORY_URL>
cd FixNow
```

Replace `<REPOSITORY_URL>` with the actual repository address.

The project root must contain:

```text
FixNow/
├── app/
├── docs/
├── tests/
├── workflows/
├── main.py
└── requirements.txt
```

Additional configuration files may be present depending on the release.

### 4.2. Verify Python

Check the installed Python version:

```bash
python3 --version
```

The reference development environment uses Python 3.14.7.

For the closest reproduction of the verified environment, use the same Python version.

### 4.3. Create a Virtual Environment

From the project root:

```bash
python3 -m venv .venv
```

Activate the environment:

macOS / Linux:

```bash
source .venv/bin/activate
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

The virtual environment isolates FixNow dependencies from other Python projects on the host.

### 4.4. Upgrade pip

```bash
python -m pip install --upgrade pip
```

### 4.5. Install Python Dependencies

Install the dependencies defined in the project requirements file:

```bash
python -m pip install -r requirements.txt
```

The project uses the following main Python packages:

| Package             | Purpose                                           |
| ------------------- | ------------------------------------------------- |
| python-telegram-bot | Telegram bot framework and application scheduling |
| ollama              | Communication with the Ollama inference runtime   |
| pydantic            | Structured data validation                        |
| httpx               | HTTP communication with the n8n webhook           |
| python-dotenv       | Environment variable loading                      |
| APScheduler         | Job scheduling support used by Telegram JobQueue  |

Verify that the primary packages can be imported:

```bash
python -c "import telegram, ollama, pydantic, httpx; print('Python dependencies OK')"
```

The application also requires Telegram JobQueue support. Verify that it is available after dependency installation. If the application reports that JobQueue is unavailable, install the JobQueue extra for the installed python-telegram-bot version:

```bash
python -m pip install "python-telegram-bot[job-queue]==22.8"
```

## 5. Install and Configure Ollama

### 5.1. Install Ollama

Download and install Ollama for the target operating system using its official installation instructions.

Ollama is responsible for running the selected local language model.

The FixNow application communicates with Ollama through the configured host address.

Default host:

```text
http://localhost:11434
```

### 5.2. Start Ollama

Ensure that the Ollama service is running.

On macOS, start the Ollama application if it is not already active.

Verify that the service responds:

```bash
ollama list
```

If Ollama is installed and available, the command should return the local model list.

### 5.3. Download the Configured Qwen Model

The current default model is:

```text
qwen3.5:2b-q4_K_M
```

Download it:

```bash
ollama pull qwen3.5:2b-q4_K_M
```

Verify that it is installed:

```bash
ollama list
```

### 5.4. Test Model Availability

Run the model:

```bash
ollama run qwen3.5:2b-q4_K_M
```

Enter a short test message to verify that the model responds.

Exit the interactive session when the test is complete.

The model must remain available through the Ollama service when FixNow is running.

### 5.5. Model Configuration

The model identifier can be changed through the environment configuration:

```env
OLLAMA_MODEL=qwen3.5:2b-q4_K_M
```

The selected model must be installed in Ollama and compatible with the expected structured response behavior.

Changing the model may affect classification quality, response consistency, inference time, and hardware requirements. A model change should be followed by application testing.

## 6. Configure Telegram

### 6.1. Create a Customer Bot

Use Telegram's official BotFather account to create a new bot.

General procedure:

1. Open Telegram.
2. Find the official BotFather account.
3. Start a conversation.
4. Use the `/newbot` command.
5. Follow the bot creation instructions.
6. Choose a bot display name.
7. Choose a unique bot username.
8. Save the generated bot token securely.

The token is required by the Python application.

Do not publish the token or include it in source control.

### 6.2. Configure the Manager Notification Channel

Prepare a Telegram group or chat where service managers should receive human-review notifications.

For a group-based setup:

1. Create or select the manager group.
2. Add the configured Telegram bot.
3. Ensure the bot is permitted to send messages.
4. Obtain the correct group chat identifier.
5. Keep the manager destination available for n8n configuration.

The manager notification destination is configured in the n8n Telegram node.

The Python `TELEGRAM_MANAGER_CHAT_ID` configuration value is present in the current application configuration but is not currently used by the Python notification flow.

## 7. Configure Google Sheets

### 7.1. Create the Request Register

Create a new Google Sheets document for the business.

Recommended document name:

`FixNow Requests`

Create a worksheet named:

`Requests`

### 7.2. Configure Column Headers

The current workflow expects the following column names:

| Column | Header           |
| ------ | ---------------- |
| A      | Date             |
| B      | Customer         |
| C      | Contact          |
| D      | Category         |
| E      | Priority         |
| F      | Appliance        |
| G      | Problem          |
| H      | Human Review     |
| I      | Status           |
| J      | Telegram User ID |
| K      | Request ID       |

Important:

The current exported n8n workflow references the final column as `Request ID ` with a trailing space.

Preserve this exact header in the initial deployment unless the Google Sheets lookup, IF expression, append mapping, and worksheet header are updated together.

### 7.3. Configure Google Sheets Access

The n8n environment must have authorization to access the target spreadsheet.

The integration account must be able to:

- Read existing request rows.
- Search for request IDs.
- Append new request rows.

The spreadsheet should be shared only with authorized business users and the configured integration account.

## 8. Configure n8n

### 8.1. Import the FixNow Workflow

The project includes the exported workflow:

`workflows/FixNow - Save Requests.json`

In the n8n interface:

1. Open the target n8n workspace.
2. Use the workflow import function.
3. Select the exported FixNow JSON file.
4. Open the imported workflow.
5. Review the imported node configuration.

The imported workflow is a deployment template. Credentials and business-specific references must be configured for the target environment.

### 8.2. Configure Header Authentication

The production webhook requires Header Auth.

Create or select an n8n Header Auth credential.

Configure:

| Property     | Value                                           |
| ------------ | ----------------------------------------------- |
| Header Name  | `X-FixNow-Token`                                |
| Header Value | A newly generated private authentication secret |

Generate a strong random secret.

Example generation command on macOS / Linux:

```bash
openssl rand -hex 32
```

Store the generated value securely.

Use the same secret in:

- The n8n Header Auth credential.
- The Python environment configuration.

Do not place the secret directly inside workflow expressions or public documentation.

Assign the Header Auth credential to the `Receive Request` webhook node.

### 8.3. Configure Google Sheets Credentials

Open the following Google Sheets nodes:

- `Get row(s) in sheet`
- `Append to FixNow Requests`

For each node:

1. Select the Google Sheets credential.
2. Select the target spreadsheet.
3. Select the `Requests` worksheet.
4. Verify the lookup column and append mappings.
5. Confirm that the Request ID field matches the worksheet header exactly.

### 8.4. Configure Manager Telegram Credentials

Open the `Notify Manager` node.

Configure:

- Telegram credentials.
- Manager chat destination.
- Notification message settings.

Verify that the target bot can send messages to the manager group.

The current workflow sends a notification only when the incoming request has:

`human_review_required = true`

### 8.5. Configure the Webhook Response Mode

Verify that the `Receive Request` webhook uses:

`Respond Using Respond to Webhook Node`

The workflow contains separate response nodes for:

- Invalid requests.
- Duplicate requests.
- Successfully appended requests.

The expected responses are:

New request:

```json
{
  "status": "saved"
}
```

Duplicate request:

```json
{
  "status": "already_saved"
}
```

Invalid request:

HTTP 400 with a JSON error response.

### 8.6. Activate the Production Workflow

After configuring the credentials and node parameters:

1. Save the workflow.
2. Review node connections.
3. Confirm that the production webhook is enabled.
4. Publish or activate the workflow using the controls available in the n8n environment.
5. Copy the production webhook URL.

The production URL typically follows this structure:

```text
https://YOUR-N8N-HOST/webhook/fixnow-save-requests
```

Use the actual production URL displayed by the target n8n environment.

Do not use the test webhook URL for normal application operation.

### 8.7. Verify Workflow Configuration

Before continuing, verify:

- The webhook uses Header Auth.
- The webhook path is correct.
- The production workflow is active.
- Google Sheets credentials are valid.
- The worksheet and field mappings are correct.
- Duplicate lookup uses the correct Request ID column.
- The manager notification node has valid Telegram credentials.
- The Respond to Webhook nodes return the intended HTTP status codes and JSON responses.

## 9. Configure the FixNow Environment

### 9.1. Create the Environment File

Create a file named `.env` in the project root.

The `.env` file must not be committed to Git.

Use the following configuration template:

```env
TELEGRAM_BOT_TOKEN=your_telegram_bot_token

N8N_WEBHOOK_URL=https://YOUR-N8N-HOST/webhook/fixnow-save-requests
N8N_WEBHOOK_TOKEN=your_header_auth_secret

OLLAMA_MODEL=qwen3.5:2b-q4_K_M
OLLAMA_HOST=http://localhost:11434
```

Replace all example values with the credentials and endpoint belonging to the target deployment.

Do not include quotation marks around simple values unless they are required by the value itself.

Do not use the same production credentials across unrelated client deployments.

### 9.2. Configuration Variable Reference

| Variable                   | Required                                | Description                                                               |
| -------------------------- | --------------------------------------- | ------------------------------------------------------------------------- |
| `TELEGRAM_BOT_TOKEN`       | Yes                                     | Customer Telegram bot token.                                              |
| `N8N_WEBHOOK_URL`          | Yes                                     | Active n8n production webhook URL.                                        |
| `N8N_WEBHOOK_TOKEN`        | Yes for delivery                        | Header authentication secret shared with n8n.                             |
| `OLLAMA_MODEL`             | No, default available                   | Ollama model identifier.                                                  |
| `OLLAMA_HOST`              | No, default available                   | Ollama service URL.                                                       |
| `TELEGRAM_MANAGER_CHAT_ID` | Not required by the current Python flow | Present in configuration but manager notifications are configured in n8n. |

The current `main()` startup function explicitly checks the Telegram bot token and n8n webhook URL.

The Outbox delivery worker also requires the webhook authentication token. A missing token prevents successful external delivery even if the Telegram bot starts.

For a client deployment, all integration values must be checked before accepting customer traffic.

## 10. Database Initialization

FixNow uses SQLite for application persistence.

The current database path is:

`data/fixnow.db`

The application initializes its database automatically when started.

The initialization process creates the required persistence structures:

- Conversations.
- Outbox.

The target environment must provide write access to the project data directory.

The directory should be included in the deployment environment even if the database file does not exist before the first run.

The database must not be copied from another business deployment because it may contain customer conversations, Telegram identifiers, request payloads, and delivery history.

## 11. Start the Application

### 11.1. Verify the Configuration

Before starting FixNow, verify the following:

- The virtual environment is active.
- Python dependencies are installed.
- The Telegram bot token is valid.
- The n8n production webhook URL is correct.
- The n8n authentication secret matches the configured credential.
- Ollama is running.
- The selected model is available.
- The n8n workflow is activated.
- The Google Sheets and manager Telegram integrations are configured.

### 11.2. Start FixNow

From the project root:

```bash
./.venv/bin/python main.py
```

When using an activated virtual environment:

```bash
python main.py
```

The application:

1. Validates the basic startup configuration.
2. Initializes SQLite.
3. Creates the Telegram application.
4. Registers command and text handlers.
5. Schedules the expired-conversation checker.
6. Schedules the Outbox delivery worker.
7. Starts Telegram polling.

Expected startup output includes:

```text
Overdue conversation checker scheduled: every 5 minutes.
FixNow Telegram bot is running...
```

The application must remain active to receive new Telegram messages and execute scheduled jobs.

### 11.3. Stop the Application

In the terminal running FixNow, press:

`Ctrl + C`

Allow the application to shut down normally.

Avoid forcefully terminating the process while it is handling an active database operation.

### 11.4. Single-Instance Operation

The current deployment assumes one active Python application instance using the same Telegram bot token and local SQLite database.

Do not start multiple copies of the application against the same deployment.

The current implementation does not include distributed worker leasing or multi-instance coordination.

## 12. Initial Deployment Verification

After startup, perform the following checks before accepting real customer requests.

### 12.1. Telegram Connection

1. Open the configured Telegram bot.
2. Send `/start`.
3. Confirm that the bot responds.
4. Send `/chatid`.
5. Confirm that the chat ID is returned.

### 12.2. AI Availability

1. Send a simple appliance repair inquiry.
2. Verify that Ollama is reachable.
3. Confirm that the bot processes the message.
4. Verify that the expected request details are extracted.

### 12.3. Clarification Behavior

1. Send an incomplete request.
2. Confirm that the bot asks a relevant question.
3. Provide the missing information.
4. Confirm that the conversation proceeds without losing previous context.

### 12.4. Request Registration

1. Submit a sufficiently complete request.
2. Wait for Outbox delivery.
3. Inspect the application output.
4. Open the Google Sheets register.
5. Verify that exactly one new row has been created.

### 12.5. Duplicate Protection

Use an existing test request ID in a controlled integration test.

Expected duplicate response:

```json
{
  "status": "already_saved"
}
```

Confirm that the duplicate request does not create another Google Sheets row.

### 12.6. Manager Notification

Submit a request that meets a human-review condition.

Verify that:

- The request is registered in Google Sheets.
- The `Human Review` field is true.
- The manager receives a Telegram notification.

### 12.7. Customer Confirmation

Confirm that:

- The customer receives an initial acknowledgement after the request is queued.
- A further delivery confirmation is received after successful webhook delivery.

### 12.8. Outbox Recovery

For a controlled test deployment:

1. Temporarily make the webhook unavailable.
2. Submit a completed request.
3. Confirm that the Outbox retains the pending request.
4. Restore the webhook.
5. Wait for the next eligible retry.
6. Confirm that the request is delivered and registered.

Do not perform failure simulation against a live business workflow without approval.

## 13. Operational Configuration and Maintenance

### 13.1. Application Availability

The Python process must remain running for:

- Telegram polling.
- Incoming message processing.
- Expired clarification checks.
- Outbox delivery attempts.

If the process stops, these operations stop until the application is restarted.

### 13.2. Ollama Availability

Ollama must be running and the configured model must be available.

Changes to the model configuration should be followed by request classification and extraction tests.

### 13.3. Database Backups

The SQLite database contains application state and delivery records.

A backup procedure should be established before business use.

Backups should be stored in a secure location with access restricted to authorized personnel.

Do not expose database backups in public repositories or demonstration archives.

### 13.4. n8n Workflow Backups

Export the configured n8n workflow after important integration changes.

Maintain a sanitized workflow template separately from client-specific deployment configuration.

Workflow exports must be reviewed before sharing because they may contain deployment identifiers and credential references.

### 13.5. Credential Rotation

If a Telegram token or webhook authentication secret is exposed or suspected to be compromised:

1. Generate a replacement credential.
2. Update the relevant Telegram or n8n configuration.
3. Update the matching application environment value.
4. Restart the application if required.
5. Perform an authenticated production webhook test.
6. Revoke the old credential.

### 13.6. Data Retention

Each business deployment must define:

- How long customer conversation records are retained.
- How completed request information is retained.
- Who can access the SQLite database.
- Who can access the Google Sheets register.
- How customer deletion or data export requests are handled.
- How backups are protected and deleted.

The current MVP does not provide an automated configurable data-retention policy.

## 14. Troubleshooting

### 14.1. Telegram Bot Does Not Start

Possible causes:

- Missing `TELEGRAM_BOT_TOKEN`.
- Incorrect token.
- Network connectivity problem.
- Another application instance is polling with the same bot token.

Recommended checks:

```bash
grep -n "TELEGRAM_BOT_TOKEN" .env
```

Verify the token locally without sharing its value.

Ensure only one FixNow application instance is running.

### 14.2. JobQueue Is Unavailable

The application requires Telegram JobQueue support.

Install the required extra:

```bash
python -m pip install "python-telegram-bot[job-queue]==22.8"
```

Restart the application.

### 14.3. Ollama Is Not Reachable

Check the Ollama service:

```bash
ollama list
```

Verify the configured host:

```env
OLLAMA_HOST=http://localhost:11434
```

Confirm that the selected model is installed.

### 14.4. Model Not Found

Download the configured model:

```bash
ollama pull qwen3.5:2b-q4_K_M
```

Verify its presence:

```bash
ollama list
```

### 14.5. Outbox Requests Remain Pending

Check:

- Whether `N8N_WEBHOOK_URL` points to the production endpoint.
- Whether the n8n workflow is active.
- Whether `N8N_WEBHOOK_TOKEN` matches the Header Auth credential.
- Whether the network can reach the n8n host.
- The most recent Outbox error.
- The next scheduled retry time.

Do not delete pending Outbox records as a troubleshooting shortcut.

### 14.6. n8n Returns HTTP 401 or 403

Possible causes:

- Incorrect Header Auth credential.
- Mismatched authentication secret.
- Credential not assigned to the webhook node.

Verify both sides of the authentication configuration.

### 14.7. n8n Returns HTTP 404

Possible causes:

- Incorrect webhook URL.
- Workflow not activated.
- Test URL used instead of the production URL.
- Incorrect webhook path.

Verify the production URL displayed by the active workflow.

### 14.8. Google Sheets Records Are Not Created

Check:

- Google Sheets credentials.
- Spreadsheet permissions.
- Worksheet selection.
- Column header names.
- Request ID lookup expression.
- Append node configuration.
- n8n execution history.

The `Request ID ` header currently includes a trailing space. This must match the configured lookup and mapping expressions.

### 14.9. Manager Does Not Receive a Notification

Check:

- Whether `human_review_required` is true in the incoming payload.
- Whether the manager notification branch was executed.
- Telegram credentials selected in the `Notify Manager` node.
- The target manager chat ID.
- Whether the bot can send messages to that chat.
- The n8n execution history.

A successful request registration response does not independently prove successful manager notification delivery.

### 14.10. Customer Does Not Receive Delivery Confirmation

Check:

- Whether the Outbox request was marked delivered.
- Whether the customer chat ID is correct.
- Whether Telegram accepted the outgoing message.
- The Python application logs.

A customer notification failure does not necessarily mean that the external request registration failed.

## 15. Deployment Checklist

Before accepting customer traffic, complete the following checklist.

### Application Environment

- [ ] Python installed.
- [ ] Virtual environment created.
- [ ] Requirements installed.
- [ ] Telegram Bot Token configured.
- [ ] Ollama installed and running.
- [ ] Required Qwen model downloaded.
- [ ] SQLite directory writable.
- [ ] `.env` configured securely.

### n8n Integration

- [ ] Workflow imported.
- [ ] Header Auth configured.
- [ ] Google Sheets credentials configured.
- [ ] Correct spreadsheet selected.
- [ ] Correct worksheet selected.
- [ ] Column headers verified.
- [ ] Duplicate lookup verified.
- [ ] Manager Telegram credentials configured.
- [ ] Manager destination configured.
- [ ] Workflow activated.
- [ ] Production webhook URL copied into `.env`.

### Functional Verification

- [ ] Telegram `/start` verified.
- [ ] Customer text message processing verified.
- [ ] AI model availability verified.
- [ ] Clarification behavior verified.
- [ ] Human-review routing verified.
- [ ] Google Sheets registration verified.
- [ ] Duplicate protection verified.
- [ ] Manager notification verified.
- [ ] Customer delivery confirmation verified.
- [ ] Outbox failure and recovery behavior verified.

### Operational Readiness

- [ ] Only one application instance is active.
- [ ] Database backup procedure established.
- [ ] Credentials stored securely.
- [ ] Customer data access restricted.
- [ ] Error monitoring responsibilities assigned.
- [ ] Known product limitations communicated to the business.

---

## 16. Deployment Completion

A FixNow deployment should be considered ready for a controlled business pilot only after the application, AI runtime, Telegram bot, n8n workflow, Google Sheets destination, and manager notification integration have been configured and tested in the target environment.

The installation process does not automatically create business-specific credentials, provision cloud services, configure customer data policies, or guarantee service availability.

Each client deployment must be verified independently.

---

**Document:** FixNow Installation and Deployment Guide
**Version:** 1.0
**Status:** Client Deployment Guide
**Product:** FixNow — AI-Powered Appliance Repair Request Management System

# FixNow — Configuration and Customization Guide

**Document Version:** 1.0
**Document Status:** Client Configuration Reference
**Product:** FixNow — AI-Powered Appliance Repair Request Management System
**Deployment Model:** Single-Business Configuration
**Last Updated:** December 2, 2026

---

## 1. Purpose

This document describes the configuration options and deployment-specific settings available in FixNow.

It provides a reference for configuring the Python application, Telegram integration, Ollama inference runtime, n8n workflow, Google Sheets request register, and manager notification channel.

The guide is intended for developers, deployment engineers, and business operators responsible for adapting FixNow to an individual appliance repair business.

The configuration model separates three categories:

1. **Environment configuration** — values loaded from the application's `.env` file.
2. **External service configuration** — credentials and settings maintained in Telegram, Ollama, n8n, and Google Sheets.
3. **Application behavior configuration** — operational limits and schedules currently defined in Python source code.

Understanding this distinction is important because not every application behavior can currently be changed through an environment variable.

## 2. Configuration Architecture

FixNow uses environment variables for deployment-specific values and maintains external integration settings in their respective platforms.

### 2.1. Configuration Sources

| Configuration Source | Responsibility | Examples |
|---|---|---|
| `.env` | Python application environment settings | Telegram token, webhook URL, authentication secret, Ollama host and model |
| `app/config.py` | Loads environment variables and defines supported categories and priorities | `REQUEST_CATEGORIES`, `PRIORITY_LEVELS` |
| Python application modules | Define current application behavior and operating limits | Clarification limit, retry schedule, background job intervals |
| Telegram | Bot identity and access | Bot token, bot name |
| Ollama | Local model runtime | Installed model and service endpoint |
| n8n Credentials | External service authentication | Header Auth, Google Sheets, Telegram credentials |
| n8n Workflow | Integration and business-specific routing | Spreadsheet selection, manager chat, field mappings |
| Google Sheets | Operational data structure | Worksheet and column names |

### 2.2. Configuration Principles

The following principles apply to a FixNow deployment:

- Secrets must not be embedded in Python source code.
- Environment-specific values must be maintained outside the public source repository.
- Each business deployment should use its own Telegram bot and integration credentials.
- n8n credentials must be configured in the target n8n environment.
- Changes to AI models must be followed by functional testing.
- Changes to Google Sheets fields must be reflected in the corresponding n8n mappings and lookup expressions.
- Changes to fixed application behavior require source-code modification and regression testing.

## 3. Environment Variables

The Python application loads environment variables through `python-dotenv`.

The current implementation uses the following variables.

### 3.1. Environment Variable Reference

| Variable | Required | Default | Description |
|---|---|---|---|
| `TELEGRAM_BOT_TOKEN` | Yes | Empty | Token used to authenticate the customer-facing Telegram bot. |
| `TELEGRAM_MANAGER_CHAT_ID` | No | None | Manager chat configuration value. Present in Python configuration but not currently used by the Python notification flow. |
| `N8N_WEBHOOK_URL` | Yes for request delivery | None | Production n8n webhook endpoint. |
| `N8N_WEBHOOK_TOKEN` | Yes for request delivery | Empty | Secret sent in the `X-FixNow-Token` header. |
| `OLLAMA_MODEL` | No | `qwen3.5:2b-q4_K_M` | Ollama model identifier. |
| `OLLAMA_HOST` | No | `http://localhost:11434` | Ollama service endpoint. |

The distinction between startup and delivery requirements is important:

- The current `main()` function explicitly checks `TELEGRAM_BOT_TOKEN` and `N8N_WEBHOOK_URL`.
- The Outbox worker independently checks `N8N_WEBHOOK_URL` and `N8N_WEBHOOK_TOKEN`.
- A missing webhook token can prevent successful request delivery even when the Telegram bot starts successfully.

For a new deployment, all required values must be configured before accepting customer traffic.

### 3.2. Environment File Template

Create a local `.env` file in the project root.

Example:

```env
TELEGRAM_BOT_TOKEN=your_telegram_bot_token

N8N_WEBHOOK_URL=https://YOUR-N8N-HOST/webhook/fixnow-save-requests
N8N_WEBHOOK_TOKEN=your_header_auth_secret

OLLAMA_MODEL=qwen3.5:2b-q4_K_M
OLLAMA_HOST=http://localhost:11434
```

Replace the example values with credentials and service addresses belonging to the target deployment.

The example does not contain real secrets.

The `.env` file must not be committed to Git or included in public project archives.

### 3.3. Environment File Management

Recommended practices:

1. Maintain `.env` locally on the application host.
2. Keep `.env` excluded from source control.
3. Provide a sanitized `.env.example` in the project repository.
4. Use unique credentials for each client deployment.
5. Restrict access to the environment file.
6. Rotate exposed credentials immediately.
7. Do not copy production credentials into demonstration environments.

The `.env.example` file is a template and must never contain active credentials.

## 4. Telegram Configuration

Telegram is the customer-facing communication channel in the current MVP.

### 4.1. Customer Bot Configuration

Each business deployment should use its own Telegram bot.

The bot token is configured through:

`TELEGRAM_BOT_TOKEN`

The token is used by the Python application to authenticate with the Telegram Bot API.

The following settings are configured through Telegram and BotFather rather than Python environment variables:

- Bot display name.
- Bot username.
- Bot profile information.
- Bot description.
- Bot commands shown in the Telegram interface.

### 4.2. Supported Commands

The current Telegram bot supports:

| Command | Behavior |
|---|---|
| `/start` | Starts a new conversation or resumes an unfinished one. |
| `/cancel` | Cancels an unfinished conversation. |
| `/chatid` | Returns the current Telegram chat ID. |

These commands are implemented in `app/telegram_bot.py`.

### 4.3. Manager Notification Configuration

Manager notifications are sent through the n8n Telegram node rather than directly by the Python application.

The following settings must be configured in n8n:

- Telegram credentials.
- Manager Telegram group or chat.
- Permission for the bot to send messages.
- Notification message content.

The current `TELEGRAM_MANAGER_CHAT_ID` variable exists in `app/config.py`, but it is not used by the current Python notification flow.

The actual manager notification destination is configured in the n8n `Notify Manager` node.

### 4.4. Business-Specific Telegram Customization

Possible customization areas include:

- Welcome message.
- Customer acknowledgement wording.
- Clarification message style.
- Cancellation confirmation.
- Customer delivery confirmation.
- Manager notification format.

Changes to message text should preserve the distinction between:

- A request saved locally and waiting for delivery.
- A request successfully delivered to the external service workflow.

The system must not tell customers that a request has been delivered before successful webhook delivery.

## 5. Ollama and AI Model Configuration

Ollama provides the local AI inference environment used by FixNow.

### 5.1. Ollama Host

The Ollama service address is configured through:

`OLLAMA_HOST`

Default:

```env
OLLAMA_HOST=http://localhost:11434
```

For a deployment using a different reachable Ollama host, the value must point to the correct service endpoint.

Network access and service availability must be verified before running the application.

### 5.2. Model Selection

The model identifier is configured through:

`OLLAMA_MODEL`

Current default:

```env
OLLAMA_MODEL=qwen3.5:2b-q4_K_M
```

The configured model must already be available in the Ollama environment.

To download the default model:

```bash
ollama pull qwen3.5:2b-q4_K_M
```

To inspect installed models:

```bash
ollama list
```

### 5.3. Model Replacement

A different compatible Ollama model may be selected by changing `OLLAMA_MODEL`.

A model replacement should be evaluated using:

- Structured JSON response consistency.
- Request category accuracy.
- Customer information extraction quality.
- Priority assessment behavior.
- Risk identification.
- Clarification question relevance.
- Inference time.
- Hardware resource consumption.

A model that responds naturally in a normal conversation is not automatically suitable for structured business request processing.

The model must be validated against the `RequestAnalysis` schema and the FixNow prompt requirements.

### 5.4. Prompt Configuration

AI analysis instructions are maintained separately from application code:

`app/prompts/request_analysis.txt`

This file defines the model's task, expected output behavior, and relevant extraction instructions.

Prompt modifications can change the quality and consistency of AI analysis without changing the Python orchestration layer.

After changing the prompt, test at least:

- Repair request classification.
- Pricing inquiry classification.
- Complaint identification.
- Appliance and problem extraction.
- Missing information handling.
- Clarification question generation.
- Potential safety risk identification.
- Structured JSON output.

Prompt changes must not override Python validation and deterministic business rules.

## 6. n8n Configuration

n8n manages external request registration and conditional manager notifications.

### 6.1. Production Webhook URL

The production webhook URL is configured through:

`N8N_WEBHOOK_URL`

Expected URL structure:

```text
https://YOUR-N8N-HOST/webhook/fixnow-save-requests
```

Use the production URL from the target n8n instance.

Do not use the test webhook URL during normal application operation.

### 6.2. Header Authentication

The Python Outbox worker sends the configured authentication secret through:

Header:

`X-FixNow-Token`

The secret is loaded from:

`N8N_WEBHOOK_TOKEN`

The same secret must be configured in the n8n Header Auth credential.

Example secret generation on macOS or Linux:

```bash
openssl rand -hex 32
```

Authentication configuration:

| Location | Setting |
|---|---|
| Python `.env` | `N8N_WEBHOOK_TOKEN` |
| n8n Credentials | Header Auth credential |
| Header name | `X-FixNow-Token` |
| Header value | The same secret configured in Python |

The secret must be unique to the deployment and must not be shared publicly.

### 6.3. Workflow Configuration

The exported workflow is maintained at:

`workflows/FixNow - Save Requests.json`

The following nodes require deployment-specific configuration:

| Node | Configuration |
|---|---|
| Receive Request | Production webhook and Header Auth credential |
| Get row(s) in sheet | Google Sheets credential, document, worksheet, and request ID lookup |
| Append to FixNow Requests | Google Sheets credential, document, worksheet, and column mapping |
| Notify Manager | Telegram credential, manager chat destination, and message settings |

The workflow should be reviewed and tested after importing it into a new n8n environment.

### 6.4. Workflow Response Contract

The current workflow returns the following response outcomes:

| Outcome | HTTP Status | Response |
|---|---:|---|
| New request registered | 200 | `{"status":"saved"}` |
| Request already registered | 200 | `{"status":"already_saved"}` |
| Minimum validation failed | 400 | JSON error response |

The Python Outbox worker currently relies on the HTTP response status code when determining whether external delivery succeeded.

Changes to workflow response codes must be evaluated together with the Outbox delivery implementation.

### 6.5. Manager Notification Rules

The `Human Review Required?` node evaluates the `human_review_required` field.

When true, the workflow executes `Notify Manager`.

When false, no manager notification is sent.

The human-review decision is calculated in Python before the webhook payload is created. n8n uses that result to choose the notification branch.

## 7. Google Sheets Configuration

Google Sheets serves as the current shared request register.

### 7.1. Document Configuration

Recommended document name:

`FixNow Requests`

Required worksheet:

`Requests`

### 7.2. Expected Column Structure

| Column | Name | Purpose |
|---|---|---|
| A | Date | Request registration timestamp |
| B | Customer | Customer name |
| C | Contact | Customer contact information |
| D | Category | Request classification |
| E | Priority | Preliminary priority |
| F | Appliance | Appliance type |
| G | Problem | Problem description |
| H | Human Review | Human-review indicator |
| I | Status | Initial business status |
| J | Telegram User ID | Telegram user identifier |
| K | Request ID | Stable request identifier |

### 7.3. Initial Status

The current workflow assigns:

`New`

This is a fixed value in the `Append to FixNow Requests` node.

The AI model does not generate the initial status.

The current MVP does not automatically implement further status transitions such as `In Progress` or `Completed`.

### 7.4. Request ID Column

The current exported workflow references the final column as:

`Request ID `

The header includes a trailing space.

The following configuration must remain consistent:

- Google Sheets worksheet header.
- `Get row(s) in sheet` lookup column.
- The `If` node expression.
- Append node field mapping.

If the header is normalized by removing the trailing space, all corresponding n8n expressions and mappings must be updated together.

### 7.5. Spreadsheet Access

The integration account must have permission to:

- Read existing request records.
- Search for request IDs.
- Append new rows.

Only authorized business users and the configured integration account should have access to customer data.

## 8. Application Behavior Parameters

Not all operating parameters are currently environment-configurable.

Some values are constants defined in Python modules.

The following table distinguishes the current application behavior from deployment-specific settings.

| Parameter | Current Value | Source |
|---|---:|---|
| Maximum clarification questions | 2 | `app/processor.py` |
| Clarification expiration period | 24 hours | `app/telegram_bot.py` |
| Expiration checker interval | 300 seconds | `app/telegram_bot.py` |
| Outbox worker interval | 60 seconds | `app/telegram_bot.py` |
| Outbox initial execution delay | 10 seconds | `app/telegram_bot.py` |
| Outbox batch limit | 20 requests | `app/outbox_delivery.py` |
| HTTP request timeout | 20 seconds | `app/outbox_delivery.py` |
| SQLite connection timeout | 10 seconds | `app/storage.py` |
| Retry delay sequence | 1, 5, 15, 30, 60, 180, 360 minutes | `app/storage.py` |
| Minimum AI confidence threshold | 0.65 | `app/business_rules.py` |

These values are part of the current implementation.

Changing them requires modifying the corresponding Python module and running regression tests.

They must not be represented as configurable `.env` settings in the current release.

## 9. Request Categories and Priority Configuration

### 9.1. Request Categories

The current application defines the following supported categories in `app/config.py`:

- `Repair Request`
- `Repair Status`
- `Pricing Inquiry`
- `General Inquiry`
- `Complaint`
- `Other / Unknown`

These categories are used by the AI output schema and application processing logic.

If a new category is introduced, the relevant prompt, schema, classification behavior, business rules, tests, and documentation must be updated consistently.

Changing only the category list in `config.py` is not sufficient.

### 9.2. Priority Levels

The supported priority values are:

- `High`
- `Medium`
- `Low`

The priority is an AI-assisted assessment.

It does not represent a contractual response-time guarantee or an automatic technician scheduling decision.

## 10. Client-Specific Configuration Profile

Each business deployment should maintain a documented configuration profile.

Recommended profile:

| Configuration Area | Client-Specific Value |
|---|---|
| Business name | Defined by client |
| Telegram bot name | Defined by client |
| Telegram customer bot token | Stored securely in `.env` |
| Ollama host | Defined by deployment |
| Ollama model | Selected and validated |
| n8n webhook URL | Client's production endpoint |
| Header Auth secret | Unique secret for deployment |
| Google Sheets document | Client's request register |
| Google Sheets worksheet | Configured worksheet |
| Manager Telegram chat | Configured in n8n |
| Request categories | Current supported categories or approved customization |
| Priority policy | Current implementation or approved customization |
| Human-review policy | Current business rules or approved customization |
| Customer message wording | Approved business wording |

A new configuration profile should be tested independently before being used for live customer requests.

## 11. Configuration Change Management

Changes to configuration should follow a controlled process.

### 11.1. Environment Changes

For changes to:

- Telegram bot token.
- n8n webhook URL.
- n8n authentication secret.
- Ollama host.
- Ollama model.

The recommended process is:

1. Update the relevant environment value.
2. Verify that the new value is correct.
3. Restart the application when required.
4. Confirm service connectivity.
5. Execute a controlled request test.

### 11.2. n8n Workflow Changes

For changes to:

- Google Sheets mappings.
- Manager notification text.
- Webhook validation.
- Duplicate lookup.
- Workflow branches.
- Credentials.

The recommended process is:

1. Export a backup of the current workflow.
2. Apply the change in n8n.
3. Review the affected nodes and connections.
4. Execute controlled test requests.
5. Confirm the production response contract.
6. Publish the verified workflow.

### 11.3. AI Prompt or Model Changes

For changes to the AI prompt or model:

1. Preserve the current working configuration.
2. Apply the change.
3. Test representative customer conversations.
4. Verify JSON structure and schema validation.
5. Verify classification and information extraction.
6. Verify clarification behavior.
7. Verify human-review decisions.
8. Keep the change only after regression testing.

### 11.4. Python Behavior Changes

For changes to hardcoded operating parameters or business rules:

1. Identify the responsible module.
2. Modify the intended setting or rule.
3. Add or update a test case.
4. Run relevant tests.
5. Verify the complete request flow.
6. Update the related documentation.

Changes to business rules must be approved by the business owner.

## 12. Configuration Validation and Troubleshooting

### 12.1. Telegram Authentication Failure

Possible causes:

- Missing bot token.
- Invalid token.
- Revoked bot token.
- Network connectivity failure.

Verify the token locally and confirm that the bot is accessible through Telegram.

Never share the token in application logs or support messages.

### 12.2. Ollama Connection Failure

Check:

- Whether Ollama is running.
- Whether `OLLAMA_HOST` points to the correct address.
- Whether the configured model is installed.
- Whether the host is reachable from the Python application.

Useful diagnostic command:

```bash
ollama list
```

### 12.3. Missing Model

If the configured model is unavailable, download it through Ollama:

```bash
ollama pull qwen3.5:2b-q4_K_M
```

If a different model is configured, use its actual model identifier.

### 12.4. n8n Authentication Failure

Check:

- `N8N_WEBHOOK_URL`.
- `N8N_WEBHOOK_TOKEN`.
- Header name `X-FixNow-Token`.
- Header Auth credential assignment.
- Production workflow activation.

The Python and n8n authentication secrets must match.

### 12.5. Google Sheets Mapping Error

Check:

- Spreadsheet access permissions.
- Worksheet name.
- Column header spelling.
- Request ID lookup expression.
- Append node field mappings.
- The trailing space in `Request ID `.

### 12.6. Manager Notification Not Received

Check:

- The incoming `human_review_required` value.
- The `Human Review Required?` IF node.
- The `Notify Manager` Telegram credential.
- The manager chat destination.
- The n8n execution history.

A successful request registration response does not independently confirm manager notification delivery.

### 12.7. Pending Outbox Requests

Check:

- Production webhook URL.
- Header authentication secret.
- n8n workflow availability.
- HTTP response or connection error.
- Outbox retry timestamp.
- Application logs.

Do not manually delete pending requests to resolve delivery problems.

## 13. Security and Configuration Protection

The following values and files must be treated as sensitive:

- Telegram bot tokens.
- n8n authentication secrets.
- Telegram manager chat identifiers.
- Google Sheets access credentials.
- Customer names and contact information.
- Telegram user identifiers.
- SQLite database contents.
- Client-specific webhook and integration information.

Recommended safeguards:

1. Keep `.env` outside version control.
2. Restrict access to environment files.
3. Use unique secrets for separate deployments.
4. Rotate credentials if they become exposed.
5. Avoid placing real customer records in demonstrations.
6. Restrict spreadsheet access to authorized users.
7. Store backups in protected locations.
8. Sanitize workflow exports before public distribution.

## 14. Future Configuration Improvements

The following enhancements may improve deployment flexibility in later releases:

- Environment-configurable clarification limits.
- Environment-configurable clarification expiration.
- Configurable Outbox polling intervals.
- Configurable retry delay sequences.
- Configurable HTTP timeouts.
- Configurable Outbox batch size.
- Configurable confidence thresholds.
- Client-specific category and priority profiles.
- Automated startup validation of all required configuration.
- Dedicated configuration validation commands.

These improvements are not part of the current implementation unless explicitly stated in the application source.

The current release uses the fixed values documented in Section 8.

---

**Document:** FixNow Configuration and Customization Guide
**Version:** 1.0
**Status:** Client Configuration Reference
**Product:** FixNow — AI-Powered Appliance Repair Request Management System

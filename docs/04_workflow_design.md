# FixNow — Workflow Design Document

**Document Version:** 1.1
**Document Status:** Implementation-Aligned Workflow Specification
**Related Documents:**
- `01_business_requirements.md`
- `02_functional_requirements.md`
- `03_system_architecture.md`

**Product:** FixNow — AI-Powered Appliance Repair Request Management System
**Workflow Name:** FixNow - Save Requests
**Workflow Platform:** n8n Cloud
**Last Updated:** December 2, 2026

---

## 1. Purpose

This document describes the workflow automation implemented in n8n for the FixNow application.

It defines the external request intake process, minimum payload validation, duplicate detection, Google Sheets record creation, conditional manager notification, webhook response behavior, and integration boundaries.

The current n8n workflow is responsible for processing completed request payloads received from the Python application.

It does not receive customer messages directly from Telegram, perform AI inference, manage clarification conversations, or control the local SQLite Outbox.

Those responsibilities belong to the Python application.

This document reflects the exported workflow configuration:

`workflows/FixNow - Save Requests.json`

## 2. Workflow Overview

### 2.1. Workflow Purpose

The workflow receives structured request data from FixNow through an authenticated HTTP webhook.

Its primary responsibilities are:

1. Receive a completed request payload from the Python application.
2. Check minimum required payload conditions.
3. Search the Google Sheets register for the same request ID.
4. Return a duplicate acknowledgement when the request already exists.
5. Append a new request to Google Sheets when no matching request exists.
6. Return a successful webhook response after the append operation.
7. Evaluate whether the request requires human review.
8. Send a Telegram notification to the configured manager when human review is required.

The workflow is designed to support repeated webhook submissions without creating duplicate request rows.

### 2.2. Workflow Trigger

| Property | Current Configuration |
|---|---|
| Workflow name | FixNow - Save Requests |
| Trigger node | Receive Request |
| Node type | Webhook |
| HTTP method | POST |
| Webhook path | `fixnow-save-requests` |
| Authentication | Header Auth |
| Authentication header | `X-FixNow-Token` |
| Response mode | Respond to Webhook Node |
| Hosting | n8n Cloud |

The production webhook URL is configured in the Python application's environment variables through `N8N_WEBHOOK_URL`.

The actual host URL and authentication secret are deployment-specific values and must not be hardcoded in public documentation.

## 3. Workflow Architecture

### 3.1. Integration Boundary

The workflow begins after the Python application has completed its request analysis and stored the outgoing payload in the local SQLite Outbox.

The workflow does not perform the following operations:

- Receive customer Telegram updates.
- Maintain customer conversation history.
- Call the Ollama model.
- Generate clarification questions.
- Validate AI output with Pydantic.
- Apply Python human-review business rules.
- Store pending delivery records.
- Schedule Outbox retries.
- Send the final customer delivery confirmation.

These operations are handled by the FixNow Python application.

### 3.2. Main Workflow Sequence

```mermaid
flowchart TD
    A["Python Outbox Worker"] -->|"HTTPS POST + Header Auth"| B["Receive Request"]
    B --> C{"Has Required Fields?"}

    C -->|"No"| D["Respond Invalid"]
    C -->|"Yes"| E["Get row(s) in sheet"]

    E --> F{"Request ID Exists?"}

    F -->|"Yes"| G["Respond to Webhook: already_saved"]
    F -->|"No"| H["Append to FixNow Requests"]

    H --> I["Respond Saved"]
    H --> J{"Human Review Required?"}

    J -->|"Yes"| K["Notify Manager"]
    J -->|"No"| L["No Manager Notification"]
```

The workflow has two distinct responsibilities after a new row is appended:

- Return the webhook result to the Python application.
- Evaluate the human-review flag and conditionally execute the manager notification.

The manager notification is not a prerequisite for the request row to be created.

## 4. Workflow Node Inventory

The current exported workflow contains the following nodes:

| Node | n8n Node Type | Responsibility |
|---|---|---|
| Receive Request | Webhook | Receives authenticated HTTP POST requests. |
| Has Required Fields | IF | Checks minimum required payload conditions. |
| Respond Invalid | Respond to Webhook | Returns HTTP 400 for invalid minimum conditions. |
| Get row(s) in sheet | Google Sheets | Searches for an existing request ID. |
| If | IF | Determines whether the request already exists. |
| Respond to Webhook | Respond to Webhook | Returns `already_saved` for duplicate requests. |
| Append to FixNow Requests | Google Sheets | Adds a new request row. |
| Respond Saved | Respond to Webhook | Returns `saved` after a successful append. |
| Human Review Required? | IF | Evaluates the human-review flag. |
| Notify Manager | Telegram | Sends a manager notification when review is required. |

The workflow uses dedicated nodes for webhook responses so that each processing route can return the appropriate HTTP result.

## 5. Detailed Workflow Stages

### 5.1. Stage 1 — Receive Request

**Node:** `Receive Request`
**Type:** Webhook

The workflow starts when the Python Outbox worker sends a request to the production n8n webhook.

The request uses:

- HTTP POST.
- JSON request body.
- Header authentication.
- `X-FixNow-Token` authentication header.

The incoming payload contains the validated request analysis and Python-generated metadata.

### 5.1.1. Incoming Payload Structure

The request body includes the following logical fields:

| Field | Description |
|---|---|
| `customer_name` | Customer name, when available. |
| `contact_information` | Customer contact information, when available. |
| `request_category` | Request classification. |
| `priority` | Preliminary request priority. |
| `appliance_type` | Appliance type, when identified. |
| `problem_description` | Customer's problem description. |
| `priority_reason` | Explanation of the assigned priority, when available. |
| `confidence` | AI confidence value, when available. |
| `risk_detected` | AI risk assessment. |
| `clarification_needed` | Clarification indicator. |
| `clarification_question` | Clarification question, when applicable. |
| `telegram_user_id` | Telegram user identifier. |
| `request_id` | Stable request identifier generated by the application. |
| `human_review_required` | Final human-review decision calculated by Python. |

The payload is generated by the Python function `build_n8n_payload()`.

The webhook receives a completed request rather than an individual customer message.

### 5.2. Stage 2 — Minimum Payload Validation

**Node:** `Has Required Fields`
**Type:** IF

The workflow performs minimum validation before accessing Google Sheets.

The current IF node checks two conditions:

| Condition | Validation |
|---|---|
| `body.request_category` | Must not be empty. |
| `body.human_review_required` | Must exist as a Boolean field. |

Both conditions must be satisfied.

The current n8n validation is intentionally limited. It does not comprehensively validate every field, data type, category value, or confidence range.

Comprehensive AI output validation is performed earlier by the Python application through Pydantic.

#### Valid Branch

When both conditions are satisfied, the request proceeds to:

`Get row(s) in sheet`

#### Invalid Branch

When either condition fails, the workflow proceeds to:

`Respond Invalid`

### 5.3. Stage 3 — Invalid Request Response

**Node:** `Respond Invalid`
**Type:** Respond to Webhook

The invalid branch returns an HTTP 400 response.

Current response body:

```json
{
  "status": "error",
  "message": "Missing required fields. Expected: customer_name, contact_information, request_category, priority, appliance_type, problem_description, human_review_required"
}
```

The error response identifies the expected request fields.

Important implementation detail:

The current `Has Required Fields` IF node directly checks only `request_category` and `human_review_required`. The response message lists additional expected fields, but those additional fields are not independently validated by this IF node.

An invalid HTTP response is treated as an unsuccessful delivery by the Python Outbox worker. The request remains pending and can be retried according to the retry schedule.

### 5.4. Stage 4 — Search for Existing Request

**Node:** `Get row(s) in sheet`
**Type:** Google Sheets

The workflow searches the configured Google Sheets worksheet for a matching request ID.

Search configuration:

| Property | Value |
|---|---|
| Lookup column | `Request ID ` |
| Lookup value | `body.request_id` |
| Operation | Get matching row(s) |
| Document | Configured FixNow Requests spreadsheet |
| Worksheet | Requests |

The lookup uses the stable request ID supplied by Python.

The current spreadsheet header and n8n mapping contain a trailing space in `Request ID `.

This detail is significant because the following IF node reads the same field name from the returned Google Sheets row.

The lookup is performed before the append operation to prevent duplicate records.

### 5.5. Stage 5 — Determine Whether a Duplicate Exists

**Node:** `If`
**Type:** IF

The IF node checks whether the Google Sheets lookup returned a non-empty request ID.

The current condition is logically equivalent to:

```javascript
{{ $json["Request ID "] }}
```

The condition is considered true when the field is not empty.

#### Duplicate Branch

When the request ID exists, the workflow executes:

`Respond to Webhook`

No additional row is appended.

#### New Request Branch

When the request ID does not exist, the workflow executes:

`Append to FixNow Requests`

This creates a new record in the operational request register.

### 5.6. Stage 6 — Duplicate Acknowledgement

**Node:** `Respond to Webhook`
**Type:** Respond to Webhook

The duplicate branch returns HTTP 200.

Current response body:

```json
{
  "status": "already_saved"
}
```

This response means that the request identifier was found in the Google Sheets register.

The duplicate branch does not:

- Create another row.
- Send another manager notification.
- Execute the append node.

The Python Outbox worker can therefore treat an already-existing request as successfully registered rather than repeatedly attempting to create it.

### 5.7. Stage 7 — Append New Request to Google Sheets

**Node:** `Append to FixNow Requests`
**Type:** Google Sheets

When no matching request ID is found, the workflow appends a new row to the configured `Requests` worksheet.

The node uses the Google Sheets append operation.

#### 5.7.1. Field Mapping

| Google Sheets Column | Incoming Value / Mapping |
|---|---|
| Date | n8n-generated timestamp in `yyyy-MM-dd HH:mm:ss` format. |
| Customer | `customer_name` |
| Contact | `contact_information` |
| Category | `request_category` |
| Priority | `priority` |
| Appliance | `appliance_type` |
| Problem | `problem_description` |
| Human Review | `human_review_required` |
| Status | Fixed value `New` |
| Telegram User ID | `telegram_user_id` |
| Request ID | `request_id` |

The Contact field mapping preserves a leading plus sign in phone numbers by prefixing the value with an apostrophe when contact information is present.

The initial business status is assigned by n8n and is not generated by the AI model.

#### 5.7.2. Request Registration Result

After the Google Sheets append operation succeeds, the workflow continues through two connected branches:

1. `Respond Saved`
2. `Human Review Required?`

The append operation is therefore the common point after which the webhook result and the manager-review decision are handled.

### 5.8. Stage 8 — Successful Request Response

**Node:** `Respond Saved`
**Type:** Respond to Webhook

After a new request is appended successfully, n8n returns HTTP 200.

Current response body:

```json
{
  "status": "saved"
}
```

The response confirms that a new request row has been created by the Google Sheets append operation.

The Python Outbox worker uses the HTTP success response to mark the Outbox item as delivered.

The Python application then:

- Records the successful delivery timestamp.
- Removes the associated completed conversation.
- Sends the customer delivery confirmation through Telegram.

The customer confirmation is handled by Python, not by the n8n workflow.

### 5.9. Stage 9 — Evaluate Human-Review Requirement

**Node:** `Human Review Required?`
**Type:** IF

After the append operation, the workflow evaluates:

`body.human_review_required`

The condition checks whether the value is Boolean `true`.

#### True Branch

The workflow executes:

`Notify Manager`

#### False Branch

No manager notification is sent.

The request remains registered in Google Sheets with the initial status `New`.

The human-review decision is calculated in Python before the webhook request is created. n8n uses the supplied Boolean value to select the notification route.

### 5.10. Stage 10 — Notify Manager

**Node:** `Notify Manager`
**Type:** Telegram

When human review is required, the workflow sends a Telegram message to the configured manager chat.

The message includes:

- Customer name.
- Contact information.
- Request category.
- Priority.
- Appliance type.
- Problem description.

Current notification message:

```text
New FixNow request needs human review

Customer: [customer_name]
Contact: [contact_information]
Category: [request_category]
Priority: [priority]
Appliance: [appliance_type]
Problem: [problem_description]
```

The actual field values are populated through n8n expressions using the original `Receive Request` node data.

The manager chat destination and Telegram credentials are configured in the n8n Telegram node.

The workflow sends this notification only when `human_review_required` is true.

The current notification does not include inline status-control buttons or manager callback handling.

## 6. Workflow Response Contract

The current workflow uses three principal response outcomes.

| Outcome | HTTP Status | Response Body | Meaning |
|---|---:|---|---|
| New request saved | 200 | `{"status":"saved"}` | A new row was appended to Google Sheets. |
| Duplicate request | 200 | `{"status":"already_saved"}` | The request ID already exists; no additional row was created. |
| Invalid request | 400 | JSON error response | Minimum required payload conditions were not satisfied. |

The response contract allows the Python application to distinguish between successful registration and a rejected request at the HTTP level.

The current Python Outbox worker checks the HTTP status code but does not independently validate the JSON response body.

The manager notification is a separate workflow branch. A successful webhook response does not independently confirm that the manager Telegram notification was delivered.

## 7. End-to-End Interaction Sequence

The following sequence describes a new request that requires human review.

```mermaid
sequenceDiagram
    participant BOT as FixNow Python Application
    participant DB as SQLite Outbox
    participant N8N as n8n Cloud
    participant SHEETS as Google Sheets
    participant MGR as Manager Telegram

    BOT->>DB: Save completed request
    BOT->>DB: Retrieve pending Outbox item
    BOT->>N8N: POST request with Header Auth
    N8N->>N8N: Validate minimum fields
    N8N->>SHEETS: Search by Request ID
    SHEETS-->>N8N: No matching record
    N8N->>SHEETS: Append new request
    SHEETS-->>N8N: Append successful
    N8N-->>BOT: HTTP 200 — saved
    N8N->>N8N: Evaluate human_review_required
    N8N->>MGR: Send review notification
    BOT->>DB: Mark Outbox item delivered
    BOT->>DB: Remove completed conversation
    BOT->>BOT: Send customer delivery confirmation
```

For a request that does not require human review, the same request validation, duplicate check, and append stages are performed. The manager notification branch is not executed.

For an already-registered request, n8n returns `already_saved` and does not append another row or execute the new-request manager notification branch.

## 8. Error Handling

### 8.1. Webhook Authentication Failure

If the request does not satisfy the configured Header Auth credential, n8n rejects the webhook request.

The Python Outbox worker receives an unsuccessful HTTP response and records the delivery failure.

The request remains pending for a later retry.

### 8.2. Minimum Payload Validation Failure

If the `Has Required Fields` node evaluates to false:

- The request does not reach Google Sheets lookup.
- The append operation is not executed.
- n8n returns HTTP 400 through `Respond Invalid`.
- Python records the unsuccessful delivery attempt.
- The Outbox item remains pending.

A persistent invalid payload requires investigation rather than assuming that another retry will correct the underlying data.

### 8.3. Duplicate Request

If the request ID is already present:

- n8n does not append another row.
- n8n returns HTTP 200 with `already_saved`.
- The request is treated as already registered.
- A new manager notification is not generated by the duplicate route.

### 8.4. Google Sheets Lookup or Append Failure

If a Google Sheets operation fails, the n8n execution may terminate unsuccessfully.

The Python worker detects an unsuccessful HTTP response when one is returned and retains the Outbox item for retry.

The exact failure details should be investigated through n8n execution history and the Google Sheets credential and document configuration.

### 8.5. Manager Notification Failure

Manager notification is performed by the n8n Telegram node after the append operation.

If the Telegram notification operation fails:

- The request row may already exist in Google Sheets.
- The manager notification may not have been delivered.
- The notification failure is available in n8n execution history.
- The current workflow does not provide a separate persistent manager-notification retry queue.

This failure is operationally distinct from request registration.

### 8.6. Customer Notification Failure

The customer delivery confirmation is sent by the Python application after successful webhook delivery.

If Telegram customer notification fails:

- The Outbox item remains marked delivered.
- The completed request remains registered externally.
- The notification failure is logged by the application.
- The current implementation does not maintain a separate persistent retry queue for customer delivery confirmations.

## 9. Duplicate Protection and Idempotency

Duplicate protection is implemented across two layers.

### 9.1. Python Outbox Uniqueness

The local Outbox uses `request_id` as a unique identifier.

Repeated attempts to enqueue an existing request do not create an additional Outbox record.

### 9.2. n8n Google Sheets Lookup

Before appending a new request, the workflow searches the Google Sheets register using the same request ID.

An existing identifier results in the `already_saved` response.

### 9.3. Practical Delivery Model

The combined design supports repeated webhook submissions while reducing the risk of duplicate Google Sheets records.

It should be described as retry-based delivery with request-ID duplicate protection, not as a distributed exactly-once transaction system.

There is no shared transaction spanning SQLite, the n8n execution, and Google Sheets.

## 10. Monitoring and Operational Verification

The workflow can be inspected through n8n execution history.

Operational checks should include:

| Area | Verification |
|---|---|
| Webhook availability | Confirm the production webhook is active and reachable. |
| Authentication | Confirm the configured Header Auth credential matches the Python environment secret. |
| Payload validation | Confirm invalid minimum payloads return HTTP 400. |
| Duplicate lookup | Confirm an existing request ID returns `already_saved`. |
| New request registration | Confirm a new request creates exactly one Google Sheets row. |
| Field mapping | Confirm all expected columns receive the correct values. |
| Manager review routing | Confirm only requests with `human_review_required = true` trigger notification. |
| Manager Telegram delivery | Inspect the Telegram node execution result. |
| Webhook responses | Confirm new and duplicate requests return the correct JSON outcomes. |

The Python application provides additional operational output for Outbox delivery attempts and failures.

The n8n execution history and Python application logs should be used together when investigating an integration issue.

The current workflow does not implement a dedicated analytics dashboard or automated KPI reporting.

## 11. Security Considerations

### 11.1. Webhook Authentication

The production webhook uses Header Auth with the header name:

`X-FixNow-Token`

The authentication secret must be maintained through n8n credentials and the Python deployment environment.

It must not be included in this document or public workflow exports.

### 11.2. Google Sheets Credentials

Google Sheets access is managed through n8n credentials.

The spreadsheet should be accessible only to authorized business users and the configured integration account.

### 11.3. Telegram Manager Credentials

Manager notification credentials are configured in the n8n Telegram node.

They must not be included in public documentation or source-control artifacts.

### 11.4. Workflow Export Protection

The workflow JSON may contain deployment-specific identifiers, expression mappings, and credential references.

Before publishing or distributing an export:

- Remove or replace customer-specific identifiers where necessary.
- Do not expose active secrets.
- Verify that credential references do not reveal sensitive information.
- Document the configuration steps required by a new business.
- Confirm that the exported workflow is safe to import into another n8n environment.

### 11.5. Customer Data Protection

Customer contact information and appliance problem descriptions must be handled as business-sensitive data.

Access to Google Sheets and manager Telegram notifications should be restricted to authorized personnel.

## 12. Configuration and Client Adaptation

A new client deployment requires configuration of the following items:

| Configuration Item | Location |
|---|---|
| Production webhook path | n8n Webhook node |
| Header Auth credential | n8n Credentials |
| Google Sheets document | Google Sheets nodes |
| Google Sheets worksheet | Google Sheets nodes |
| Spreadsheet column mapping | Append to FixNow Requests node |
| Manager Telegram credentials | n8n Telegram node credentials |
| Manager chat destination | Notify Manager node |
| Production webhook URL | Python `.env` file |
| Webhook authentication token | Python `.env` file and n8n Header Auth credential |

The Google Sheets worksheet must contain headers that match the node mappings.

The current `Request ID ` header includes a trailing space. If this field is renamed, the lookup filter, IF expression, append mapping, and worksheet header must be updated consistently.

The new client must also configure the Python application, Telegram bot, Ollama host, and model independently of this n8n workflow.

## 13. Current Workflow Limitations

The current workflow has the following known limitations:

1. It processes completed request payloads rather than incoming customer Telegram messages.
2. It does not perform AI inference or communicate with Ollama.
3. Minimum validation checks only the request category and existence of the human-review field.
4. It does not perform comprehensive JSON Schema validation for every incoming field.
5. It does not maintain a complete operational request lifecycle.
6. New records receive only the initial `New` status.
7. Manager status updates through Telegram inline buttons or commands are not implemented.
8. Manager notification delivery is not backed by a dedicated persistent retry queue.
9. Customer notification delivery is handled by Python rather than this workflow.
10. A successful webhook response does not independently guarantee successful manager notification delivery.
11. The workflow does not include an analytics or reporting dashboard.
12. The current workflow is configured for one business spreadsheet and one manager notification destination.
13. The workflow has not been validated as a multi-tenant automation service.

These limitations define the scope of the current n8n integration and should be considered when adapting the workflow for another business.

## 14. Future Workflow Enhancements

Potential future improvements include:

- More comprehensive webhook payload validation.
- A dedicated manager notification recovery workflow.
- Operational status update workflows.
- Additional business system integrations.
- Centralized error alerting and monitoring.
- Workflow execution metrics and KPI reporting.
- Client-specific workflow templates.
- Additional messaging channels.
- Automated request lifecycle management.

These enhancements are future opportunities and are not part of the current implementation.

---

**Document:** FixNow Workflow Design Document
**Version:** 1.1
**Status:** Implementation-Aligned Workflow Specification
**Workflow:** FixNow - Save Requests
**Platform:** n8n Cloud
**Product:** FixNow — AI-Powered Appliance Repair Request Management System

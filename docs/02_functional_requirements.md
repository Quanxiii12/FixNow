# FixNow — Functional Requirements Document (FRD)

- **Document Version:** 1.1
- **Document Status:** Implementation-Aligned MVP Specification
- **Related Document:** `01_business_requirements.md`
- **Product:** FixNow — AI-Powered Appliance Repair Request Management System
**Product Category:** AI-Assisted Customer Service Automation
**Last Updated:** December 1, 2026

---

## 1. Purpose

This document defines the functional behavior of FixNow and describes how its implemented components interact to process appliance repair inquiries.

It specifies the responsibilities of the Telegram interface, Python application, AI processing module, business rules, SQLite persistence layer, Outbox delivery mechanism, n8n workflow, Google Sheets integration, and manager notification process.

The document serves as a functional reference for:

- Product maintenance and further development.
- Client-specific configuration and deployment.
- System verification and acceptance testing.
- Technical documentation and handover.
- Future integration and product enhancements.

The requirements in this document describe the current MVP implementation. Proposed future capabilities are explicitly identified as out of scope.

## 2. System Overview

FixNow is a Telegram-based customer request intake and automation system.

The application uses a locally hosted Ollama language model to analyze customer conversations and extract structured request information. Python validates the AI output, applies deterministic business rules, manages clarification dialogue, and stores conversation state in SQLite.

When a request is ready for submission, the application places it in a persistent Outbox. A background worker sends the request to an authenticated n8n webhook. The n8n workflow validates selected payload fields, checks for duplicate request IDs, appends new requests to Google Sheets, and sends a Telegram notification to the manager when human review is required.

### 2.1. Main Components

| Component | Technology | Responsibility |
|---|---|---|
| Customer interface | Telegram Bot API | Receives text messages and sends customer responses. |
| Application entry point | Python (`main.py`) | Starts the FixNow application. |
| Bot application | Python, python-telegram-bot | Manages Telegram updates, commands, conversations, and background jobs. |
| AI processing | Ollama, Qwen model | Analyzes the complete conversation and returns structured JSON. |
| AI response validation | Pydantic | Validates the structure and allowed values of the AI result. |
| Business logic | Python | Determines clarification behavior and human-review requirements. |
| Local persistence | SQLite | Stores conversations, request IDs, analysis snapshots, and pending deliveries. |
| Outbox worker | Python, HTTPX | Delivers pending requests and schedules retries after failures. |
| Workflow integration | n8n Cloud | Receives requests, performs validation and duplicate checks, and coordinates external actions. |
| Request register | Google Sheets | Stores accepted customer requests. |
| Manager notification | Telegram through n8n | Notifies the configured manager group about requests requiring human review. |

### 2.2. Processing Architecture

The main processing sequence is:

1. Telegram receives a customer message.
2. The Python application identifies the customer and loads the existing conversation or creates a new one.
3. SQLite stores the conversation and its stable request ID.
4. The complete conversation is passed to the AI processing module.
5. Ollama returns structured JSON.
6. Python normalizes and validates the response using Pydantic.
7. Deterministic business rules evaluate whether clarification or human review is required.
8. The bot asks a clarification question or prepares the completed request.
9. A completed request is saved in the SQLite Outbox.
10. The Outbox worker submits the request to the authenticated n8n webhook.
11. n8n validates the payload and checks for an existing request ID.
12. A new valid request is appended to Google Sheets.
13. Requests requiring human review trigger a Telegram notification.
14. After a successful webhook response, Python marks the Outbox item as delivered, removes the associated conversation, and sends the customer a delivery confirmation.

## 3. Functional Requirements

### 3.1. Telegram Customer Interface

**FR-01: Receive Customer Messages**

The system must receive text messages sent to the configured Telegram bot.

Requirements:

- The system must identify the Telegram user and chat associated with the incoming message.
- The system must ignore empty text messages.
- The system must not process Telegram commands as ordinary customer messages.
- The system must use the Telegram user ID to locate an existing conversation.
- The system must preserve the conversation context when the customer sends additional messages.
- Unsupported or unidentifiable message contexts must be handled without attempting to process an unknown customer.

Current implementation: Telegram text messages are handled by the `handle_message` function.

**FR-02: Start and Resume Conversations**

The bot must support the `/start` command.

Behavior:

- When no unfinished conversation exists, the bot welcomes the customer and invites them to describe the appliance problem.
- When an unfinished conversation exists, the bot informs the customer and asks them to continue it.
- The existing conversation must not be discarded simply because the customer issues `/start` again.

**FR-03: Cancel an Unfinished Conversation**

The bot must support the `/cancel` command.

Behavior:

- If an unfinished conversation exists, it must be removed from SQLite.
- The customer must receive a confirmation that the conversation was cancelled.
- If no unfinished conversation exists, the bot must inform the customer accordingly.

Cancellation applies to the unfinished local conversation. It does not reverse a request that has already been delivered to the external workflow.

**FR-04: Retrieve Chat ID**

The bot must support the `/chatid` command.

The command returns the ID of the current Telegram chat. It is an operational utility that can assist with configuring Telegram integrations.

### 3.2. Conversation Management

**FR-05: Maintain Conversation Context**

The system must maintain the full customer and assistant message history while a request is being processed.

Requirements:

- Customer messages must be stored with the `user` role.
- Bot clarification messages must be stored with the `assistant` role.
- The complete conversation must be available to the AI processing module.
- The system must preserve the conversation across application restarts.
- Each active conversation must have a stable request ID.
- The system must preserve the latest validated AI analysis snapshot where available.

**FR-06: Assign and Preserve Request IDs**

Each conversation must receive a unique request identifier.

Requirements:

- A new request ID must be generated when a new conversation is created.
- The same request ID must be reused throughout that conversation.
- The request ID must be included in the outgoing n8n payload.
- The request ID must be used to prevent repeated Outbox entries and duplicate Google Sheets records.
- An existing request ID must not be replaced during normal conversation updates.

The current implementation uses UUID values for request identification.

**FR-07: Persist Conversation Data**

The SQLite conversations table must maintain the following information:

| Field | Purpose |
|---|---|
| `telegram_user_id` | Unique Telegram user identifier. |
| `chat_id` | Telegram chat identifier. |
| `request_id` | Stable request identifier. |
| `messages_json` | Serialized conversation history. |
| `clarification_count` | Number of clarification questions asked. |
| `created_at` | Conversation creation timestamp. |
| `updated_at` | Last conversation update timestamp. |
| `last_question_at` | Timestamp of the latest clarification question, where applicable. |
| `last_analysis_json` | Snapshot of the latest validated AI analysis. |

The database must be initialized automatically when the application starts.

The initialization process must support the current schema migration logic without requiring manual creation of the database tables.

### 3.3. AI Processing

**FR-08: Analyze Customer Conversations**

The AI processing module must analyze the complete conversation rather than interpreting only the most recent customer message.

Requirements:

- The system must use the configured Ollama host and model.
- The system must load its analysis instructions from `app/prompts/request_analysis.txt`.
- Conversation messages must be provided with their corresponding user and assistant roles.
- The AI must return a JSON object in the expected structure.
- The AI must analyze the request rather than directly answer the customer's service or repair question.
- The AI must not provide troubleshooting instructions, technical diagnoses, repair recommendations, price estimates, or repair promises.

**FR-09: Classify Customer Requests**

The AI must assign exactly one primary request category from the supported list.

| Category | Description |
|---|---|
| Repair Request | Customer reports an appliance malfunction or requests a repair. |
| Repair Status | Customer asks about an existing repair or service request. |
| Pricing Inquiry | Customer asks about repair or service prices. |
| General Inquiry | Customer asks a general question about the business or its services. |
| Complaint | Customer expresses dissatisfaction with service quality, staff behavior, or a previous repair. |
| Other / Unknown | The request cannot be reliably classified into another supported category. |

The returned category must be validated against the predefined Pydantic schema.

**FR-10: Extract Customer and Request Information**

The AI must extract information explicitly available in the conversation.

Supported AI analysis fields:

| Field | Data Type | Description |
|---|---|---|
| `customer_name` | String or null | Customer name, when provided. |
| `contact_information` | String or null | Phone number or other contact information. |
| `request_category` | Supported category | Primary request classification. |
| `priority` | High, Medium, Low, or null | Preliminary request priority. |
| `appliance_type` | String or null | Appliance type. |
| `problem_description` | String or null | Concise description of the reported issue. |
| `priority_reason` | String or null | Explanation for the assigned priority. |
| `confidence` | Number or null | AI confidence value between 0 and 1. |
| `risk_detected` | Boolean or null | Whether a potential safety or serious risk is detected. |
| `clarification_needed` | Boolean or null | Whether additional customer information is required. |
| `clarification_question` | String or null | One relevant follow-up question. |

Additional metadata is added by Python before external submission:

- `telegram_user_id`
- `request_id`
- `human_review_required`

The AI model must not be treated as the source of the stable request ID or the final human-review decision.

Extraction rules:

- Only information explicitly supported by the conversation may be extracted.
- Missing information must be represented using null values.
- The AI must not invent names, telephone numbers, appliance types, or malfunction descriptions.
- Information suggested by the bot must not be considered confirmed until the customer confirms it.
- The problem description must remain factual and must not contain an invented technical diagnosis.

**FR-11: Determine Preliminary Priority**

The AI analysis must support the following priority levels:

| Priority | Description |
|---|---|
| High | Urgent situation, possible safety hazard, serious damage, or other reason for prompt attention. |
| Medium | Ordinary appliance malfunction requiring repair service without clear evidence of urgency. |
| Low | Non-urgent informational or pricing inquiry that does not report an urgent malfunction. |
| null | Available information is insufficient to assess the priority reliably. |

The AI must provide a priority reason when a priority is assigned.

Priority is preliminary and does not represent a contractual service-level commitment.

### 3.4. AI Output Validation

**FR-12: Normalize and Validate AI Output**

The system must normalize and validate the AI response before using it.

Requirements:

- The response must be valid JSON.
- The response must contain a JSON object.
- Field names must be normalized to the expected schema format.
- String representations of null values and empty text values must be normalized where applicable.
- The request category must belong to the supported category list.
- The priority must be one of the supported priority values or null.
- Confidence must be a numeric value between 0 and 1 or null.
- Boolean fields must satisfy the schema.
- The complete result must pass Pydantic validation.

Invalid JSON or a response that does not satisfy the schema must result in a processing error rather than being accepted as a valid request analysis.

**FR-13: Preserve AI Processing Boundaries**

The AI module must be limited to request understanding and structured data extraction.

It must not:

- Make a final business decision about customer eligibility.
- Promise a final repair price.
- Promise a repair or appointment date.
- Diagnose an appliance or suggest repairs.
- Override deterministic human-review rules.
- Generate missing customer information.

Python remains responsible for application control flow, validation, and business-rule enforcement.

### 3.5. Clarification Management

**FR-14: Determine Whether Clarification Is Required**

The system must evaluate whether the available conversation information is sufficient for useful initial request registration.

When clarification is needed, the system must generate one relevant question at a time.

**FR-15: Generate Relevant Clarification Questions**

Clarification behavior must follow the category and conversation context.

For Repair Requests:

- If the appliance type is unknown, the bot should ask which appliance needs repair.
- If the appliance is known but the problem is unclear, the bot should ask what happens when the customer uses it.
- If the appliance and a concrete malfunction are already known, the request can proceed to initial registration.
- Optional technical details such as brand, model number, serial number, and purchase date are not required during initial registration.

For other categories:

- The question should focus on the information necessary to understand the request.
- The system should not request unrelated details.
- A repeated clarification question should be avoided.
- Complaints and conversations containing potential safety risks must not be delayed by clarification when the human-review rules require escalation.

**FR-16: Limit Clarification Attempts**

The application must enforce a maximum of two clarification questions per conversation.

Requirements:

- The application must track the clarification count in SQLite.
- Only one question may be sent in a single clarification response.
- The application must avoid repeating questions already asked.
- After the maximum is reached, unresolved requests must proceed to human review rather than requesting unlimited additional information.

**FR-17: Persist Clarification State**

When the bot asks a question, it must:

- Add the assistant question to the conversation history.
- Increment the clarification counter.
- Store the timestamp of the question.
- Preserve the request ID.
- Persist the conversation before sending the customer-facing question.

### 3.6. Human Review and Escalation

**FR-18: Determine Human-Review Requirement**

The final human-review decision must be determined by Python business rules.

The current implementation uses the following conditions:

| Condition | Human Review |
|---|---|
| Request category is Complaint | Required |
| Potential risk is detected | Required |
| Risk assessment is missing or null | Required |
| Clarification assessment is missing or null | Required |
| Clarification is required but clarification is exhausted | Required |
| Clarification is required but no valid question is available | Required |
| Request category is Other / Unknown after clarification processing | Required |
| Repair Request has no problem description | Required |
| AI confidence is missing | Required |
| AI confidence is below 0.65 | Required |
| Valid clarification is still available and the other review rules do not apply | Not required at that stage |

These rules are enforced by the Python `requires_human_review` function and are separate from the model's own classification.

**FR-19: Submit Requests Requiring Human Review**

The system must submit a completed request even when human review is required.

Human review must be indicated through the `human_review_required` field in the outgoing payload.

A flagged request must not be discarded solely because the AI result is uncertain or the case requires a manager's decision.

**FR-20: Notify the Manager**

The n8n workflow must send a Telegram notification when `human_review_required` is true.

The current manager notification contains:

- Customer name.
- Contact information.
- Request category.
- Priority.
- Appliance type.
- Problem description.

The notification is sent to the manager Telegram chat configured in n8n.

Routine requests that do not require human review are not intended to trigger this notification.

The current implementation does not provide manager status-update buttons or manager command processing.

### 3.7. Request Submission and Outbox

**FR-21: Build the External Request Payload**

Before submission, Python must create a structured payload containing the validated AI analysis fields and application metadata.

The payload must include:

- Customer name.
- Contact information.
- Request category.
- Priority.
- Appliance type.
- Problem description.
- Priority reason.
- Confidence.
- Risk assessment.
- Clarification fields.
- Telegram user ID.
- Stable request ID.
- Human-review indicator.

The payload must be JSON serializable.

**FR-22: Save Completed Requests to the Outbox**

Before attempting external delivery, the application must save the completed request in the SQLite Outbox.

The Outbox must contain:

| Field | Purpose |
|---|---|
| `request_id` | Primary identifier for the outgoing request. |
| `telegram_user_id` | Customer Telegram user ID. |
| `chat_id` | Customer chat ID. |
| `payload_json` | Serialized webhook payload. |
| `customer_message` | Customer confirmation text to be sent after successful delivery. |
| `status` | Outbox state: pending or delivered. |
| `attempt_count` | Number of unsuccessful delivery attempts. |
| `next_attempt_at` | Time when the request becomes eligible for another attempt. |
| `last_error` | Most recent delivery error, if any. |
| `created_at` | Outbox creation timestamp. |
| `updated_at` | Last update timestamp. |
| `delivered_at` | Successful delivery timestamp, when available. |

The request ID must be unique in the Outbox.

Repeated attempts to enqueue an existing request ID must not create another record or replace the original payload.

**FR-23: Deliver Pending Requests**

The Outbox worker must submit eligible pending requests to the configured n8n production webhook.

Requirements:

- Delivery must use HTTP POST.
- The payload must be sent as JSON.
- The request must include the configured `X-FixNow-Token` header.
- The HTTP client must use a finite request timeout.
- HTTP errors and connection errors must be recorded.
- A successful HTTP response must allow the item to be marked delivered.
- A failed delivery must leave the item pending.

The current worker runs as a recurring background job every 60 seconds, with an initial execution after 10 seconds.

**FR-24: Retry Failed Deliveries**

The application must schedule another attempt after a failed webhook or connection request.

Current retry delays are:

| Failed attempt | Delay before next attempt |
|---|---:|
| 1 | 1 minute |
| 2 | 5 minutes |
| 3 | 15 minutes |
| 4 | 30 minutes |
| 5 | 60 minutes |
| 6 | 180 minutes |
| 7 and subsequent attempts | 360 minutes |

The retry schedule is implemented in the SQLite storage layer.

The system must retain the latest error message and update the next retry timestamp.

The current implementation does not define a permanent maximum number of attempts or a separate dead-letter queue. After the final configured delay is reached, further failures continue using the final delay.

**FR-25: Complete Successful Delivery**

When a pending request receives a successful HTTP response:

- The application must mark the Outbox record as delivered.
- The application must record the delivery timestamp.
- The associated conversation must be removed from SQLite in the same database transaction.
- The application must send the stored delivery confirmation to the customer through Telegram.

If the customer notification fails after the request has been marked delivered, the application logs the notification error. Customer notification delivery does not reverse the successful webhook delivery status.

**FR-26: Confirm Queued Requests to Customers**

After a new completed request is safely saved in the Outbox, the customer must receive a message confirming that the request has been saved and is being forwarded to the service team.

The wording must distinguish this state from confirmed external delivery.

When the webhook delivery succeeds, the customer must receive a further confirmation that the request was delivered to the service team.

If the same request is already in the Outbox:

- A delivered request must be identified as already delivered.
- A pending request must be identified as saved and waiting for delivery.
- A repeated enqueue operation must not create an additional request.

### 3.8. Incomplete Conversation Expiration

**FR-27: Detect Unanswered Clarification Requests**

The application must identify conversations in which:

- A clarification question has been sent.
- The customer has not replied.
- The last message in the stored conversation is an assistant message.
- The clarification question has remained unanswered for more than 24 hours.

The expiration check runs as a recurring background job every five minutes.

**FR-28: Submit Expired Conversations for Human Review**

When an unanswered conversation expires:

- The system must reload the current conversation state.
- It must verify that the request ID and clarification timestamp still match the expired record.
- It must restore the latest validated AI analysis snapshot when available.
- It must submit the incomplete request with human review required.
- It must save the request in the Outbox before external delivery.
- The conversation must remain available until successful Outbox delivery.

The expiration handler must avoid queuing the same request more than once.

### 3.9. n8n Integration

**FR-29: Receive Authenticated Webhook Requests**

The n8n workflow must expose the configured production webhook for incoming FixNow request payloads.

Requirements:

- The webhook must accept HTTP POST requests.
- Header authentication must be enabled.
- The authentication header name must be `X-FixNow-Token`.
- The request body must be processed as JSON.
- The workflow must respond through its configured Respond to Webhook nodes.

**FR-30: Validate Minimum Required Payload Conditions**

The current `Has Required Fields` node checks:

- `request_category` is not empty.
- `human_review_required` exists.

When these conditions are not satisfied, n8n returns an HTTP 400 response with a JSON error message.

This is the current minimum validation logic. It does not perform comprehensive type and content validation for every payload field.

**FR-31: Prevent Duplicate Google Sheets Records**

Before appending a new request, n8n must search the Google Sheets register using the request ID.

Behavior:

- If the request ID already exists, the workflow must return HTTP 200 with `{"status":"already_saved"}`.
- The existing row must not be appended again.
- If the request ID does not exist, the workflow proceeds to the append operation.

**FR-32: Store New Requests in Google Sheets**

For an accepted new request, n8n must append one row to the configured worksheet.

Current logical fields:

| Google Sheets Column | Source |
|---|---|
| Date | n8n-generated timestamp |
| Customer | `customer_name` |
| Contact | `contact_information` |
| Category | `request_category` |
| Priority | `priority` |
| Appliance | `appliance_type` |
| Problem | `problem_description` |
| Human Review | `human_review_required` |
| Status | Fixed initial value `New` |
| Telegram User ID | `telegram_user_id` |
| Request ID | `request_id` |

The current exported workflow uses a Google Sheets header named `Request ID ` with a trailing space. The worksheet header and n8n field mapping must remain consistent unless they are deliberately normalized together.

**FR-33: Return Successful Webhook Responses**

When a new request is appended successfully, n8n must return HTTP 200 with:

`{"status":"saved"}`

When the same request ID already exists, n8n must return HTTP 200 with:

`{"status":"already_saved"}`

When minimum required conditions fail, n8n must return HTTP 400 with a JSON error response.

The current Outbox worker treats HTTP success as delivery success and does not independently validate the response JSON status.

**FR-34: Notify the Manager After Request Registration**

After a request is appended, the workflow must evaluate the `human_review_required` value.

If true, the workflow must execute the manager notification node.

The manager notification is a separate workflow branch from the webhook response branch. Therefore, a successful webhook response confirms request registration but does not independently guarantee that the Telegram manager notification was delivered successfully.

## 4. Data Requirements

### 4.1. AI Analysis Object

The structured AI analysis must conform to the `RequestAnalysis` Pydantic model.

The model defines:

- Nullable customer and contact information.
- One supported request category.
- Optional priority from the supported values.
- Nullable appliance and problem descriptions.
- Nullable priority reason.
- Confidence constrained between 0 and 1.
- Nullable risk assessment.
- Nullable clarification indicator and question.

The AI analysis object does not contain the stable request ID, Telegram user ID, or final human-review decision. These fields are added by the Python application.

### 4.2. Conversation Entity

The conversation entity represents the active customer interaction.

It is stored in SQLite and includes the message history, request ID, clarification state, timestamps, and latest analysis snapshot.

The Telegram user ID is the primary key of the current conversation table. The current implementation is therefore designed around one active conversation record per Telegram user.

### 4.3. Outbox Entity

The Outbox entity represents a completed request waiting for delivery or already delivered.

The `request_id` is the primary key. The current allowed statuses are:

- `pending`
- `delivered`

The Outbox is an application delivery queue, not a complete business request lifecycle or CRM status history.

### 4.4. Google Sheets Request Entity

The Google Sheets row represents a request accepted by the external workflow.

The initial business status is `New`.

The current workflow does not automatically implement subsequent manager status transitions such as `In Progress` or `Completed`.

## 5. Error Handling Requirements

### 5.1. Telegram Errors

The system must handle message-processing errors without silently discarding the saved conversation state.

Customer-facing error messages must be understandable and must not expose credentials or internal stack traces.

### 5.2. AI Errors

The system must reject invalid JSON and schema-invalid AI results.

The application must log processing errors and inform the customer that processing could not be completed, while preserving the conversation where possible.

### 5.3. n8n and Network Errors

Failed HTTP or connection attempts must be recorded in the Outbox.

The item must remain pending and become eligible for retry according to the retry schedule.

### 5.4. Customer Notification Errors

Failure to send the post-delivery customer confirmation must be logged separately from the external webhook delivery result.

A customer notification failure must not mark a successfully delivered request as pending again.

### 5.5. Manager Notification Errors

Manager notification delivery is performed by n8n. Failures must be investigated through n8n execution history and Telegram integration configuration.

The current application does not maintain a separate persistent manager-notification retry queue.

## 6. Non-Functional Requirements

### 6.1. Reliability

- Conversation state must be stored in SQLite.
- Completed request payloads must be stored before external delivery.
- Outbox records must survive application restarts.
- Temporary delivery failures must trigger retry scheduling.
- Duplicate request IDs must not create additional Outbox entries.
- The n8n workflow must prevent duplicate Google Sheets rows for the same request ID.

### 6.2. Security

- Telegram bot tokens and webhook authentication secrets must be stored outside the source code.
- The n8n webhook must use header authentication.
- Secrets must not be included in public repositories, exported documentation, screenshots, or client demonstration material.
- Google Sheets access must be restricted to authorized users.
- Manager notifications must be delivered to the configured manager chat.
- Customer contact details and Telegram identifiers must be treated as business-sensitive data.

The current SQLite database does not provide application-level encryption at rest. Deployment environments must use appropriate operating-system and storage access controls.

### 6.3. Performance

- The bot should respond to customer messages without unnecessary processing delays.
- AI processing time depends on the configured Ollama host, model, hardware, and conversation length.
- Webhook delivery uses a finite HTTP timeout.
- The current implementation has not been validated against a formal throughput target or concurrent-user service-level objective.

### 6.4. Maintainability

- Application responsibilities must remain separated into logical Python modules.
- AI instructions must remain separate from application source code.
- Business rules must remain separate from model-generated analysis.
- Environment configuration must be separated from application logic.
- n8n workflow configuration must be maintained as an exportable JSON artifact.

### 6.5. Operational Availability

- The Python application and its background jobs must be running for Telegram polling, AI analysis, expiration checks, and Outbox delivery.
- Ollama must be reachable by the application.
- n8n Cloud and Google Sheets must be reachable for external request registration.
- A single application instance is assumed for the current polling and local SQLite deployment.
- The current MVP does not provide high availability, automatic failover, or multi-instance coordination.

## 7. Configuration Requirements

The application must use environment-based configuration for deployment-specific values.

The current configuration includes:

| Variable | Purpose |
|---|---|
| `TELEGRAM_BOT_TOKEN` | Telegram bot authentication token. |
| `TELEGRAM_MANAGER_CHAT_ID` | Manager chat configuration value. It is not currently consumed by the Python notification flow; the manager chat is configured in the n8n Telegram node. |
| `N8N_WEBHOOK_URL` | Production n8n webhook endpoint. |
| `N8N_WEBHOOK_TOKEN` | Header authentication secret used for webhook requests. |
| `OLLAMA_MODEL` | Ollama model identifier. |
| `OLLAMA_HOST` | Ollama service address. |

Sensitive configuration values must be provided through a local environment file or deployment environment variables and must not be committed to source control.

## 8. External Dependencies

The current MVP depends on:

- Python runtime.
- `python-telegram-bot` with JobQueue support.
- Ollama Python client and a locally available Ollama service.
- The configured Qwen model or another compatible model.
- Pydantic for structured validation.
- HTTPX for webhook delivery.
- SQLite for local persistence.
- python-dotenv for local environment configuration.
- Telegram Bot API.
- n8n Cloud.
- Google Sheets.
- Telegram credentials configured in n8n for manager notifications.

The current installation requires the dependencies listed in `requirements.txt`.

## 9. Functional Acceptance Criteria

The following criteria define the expected behavior of the current MVP. Test results must be recorded separately in the test report.

| ID | Acceptance Criterion |
|---|---|
| AC-01 | The application starts through the main entry point and initializes the SQLite database. |
| AC-02 | The Telegram bot receives supported text messages. |
| AC-03 | `/start` welcomes a new customer and resumes an unfinished conversation. |
| AC-04 | `/cancel` deletes an unfinished conversation and provides a customer response. |
| AC-05 | `/chatid` returns the current Telegram chat ID. |
| AC-06 | The AI analyzes the complete conversation using the configured Ollama model. |
| AC-07 | The AI returns a structured result that passes Pydantic validation. |
| AC-08 | The system uses only the supported request categories and priority values. |
| AC-09 | Missing customer information is not invented. |
| AC-10 | The system asks no more than two clarification questions per conversation. |
| AC-11 | Repeated clarification questions are avoided where possible. |
| AC-12 | Complaints, potential risks, missing risk assessments, low-confidence results, and other configured conditions are routed for human review. |
| AC-13 | Conversation messages, request IDs, clarification counters, and analysis snapshots persist in SQLite. |
| AC-14 | Completed requests are saved to the Outbox before external delivery. |
| AC-15 | The Outbox worker sends pending requests to the authenticated n8n webhook. |
| AC-16 | Failed webhook and network attempts remain pending and receive a retry schedule. |
| AC-17 | A valid new request is appended to the configured Google Sheets worksheet. |
| AC-18 | Repeated submission of the same request ID does not create an additional Google Sheets row. |
| AC-19 | Requests flagged for human review trigger the configured Telegram manager notification. |
| AC-20 | New Google Sheets rows receive the initial `New` status. |
| AC-21 | After successful webhook delivery, the Outbox item is marked delivered and the customer receives a delivery confirmation. |
| AC-22 | An unanswered clarification older than 24 hours is submitted for human review. |
| AC-23 | The application handles invalid AI responses and integration failures without silently treating them as successful processing. |

## 10. Current Limitations

The current MVP has the following functional limitations:

1. Telegram is the only implemented customer messaging channel.
2. Customer intake supports text messages; image, video, and voice processing are not implemented.
3. Ollama and the selected model must be available to the application.
4. A separate durable queue for failed AI analysis is not implemented.
5. The manager notification is not backed by a dedicated persistent notification retry queue.
6. Manager status changes through Telegram buttons or commands are not implemented.
7. The Google Sheets register stores the initial request record and `New` status; a full request lifecycle workflow is not implemented.
8. The system does not provide appointment scheduling, technician dispatch, payments, invoicing, or full CRM functionality.
9. The current application is designed for a single configured business environment rather than multiple tenants.
10. Performance benchmarks, load testing, high availability, and production service-level guarantees have not been established.
11. Customer data retention, deletion policies, and regulatory compliance procedures must be defined for each client deployment.

## 11. Future Functional Enhancements

Potential future capabilities include:

- Additional customer messaging channels.
- Voice and image-based request intake.
- CRM and field-service management integrations.
- Manager-facing status updates and request lifecycle management.
- Appointment scheduling and technician assignment.
- Reporting, operational dashboards, and KPI monitoring.
- Configurable business-specific categories and escalation rules.
- Multi-business deployment profiles.
- More advanced monitoring and notification recovery.

These enhancements are not part of the current MVP and must not be presented as implemented functionality.

---

**Document:** FixNow Functional Requirements Document
**Version:** 1.1
**Status:** Implementation-Aligned MVP Specification
**Product:** FixNow — AI-Powered Appliance Repair Request Management System

# FixNow — Business Requirements Document (BRD)

- **Document version:** 1.1
- **Document status:** MVP baseline — aligned with the current implementation
**Product status:** Commercially oriented, client-adaptable MVP
**Product category:** AI-assisted service intake and business-process automation
**Primary market:** Appliance repair and maintenance businesses
**Last updated:** December 1, 2026

---

## 1. Executive Summary

FixNow is an AI-powered customer request intake and routing system designed for appliance repair businesses. It helps service teams collect structured information from customer conversations, identify the type and urgency of a request, ask for missing details, and transfer completed requests into a shared operational register.

Customers interact with FixNow through a Telegram bot. A Python application manages the conversation, invokes a locally hosted Ollama language model for structured request analysis, validates the model output, applies deterministic business rules, and stores conversation state and pending deliveries in SQLite. Completed requests are sent through an authenticated n8n webhook. The n8n workflow validates the payload, prevents duplicate records using a stable request ID, writes the request to Google Sheets, and notifies the manager when human review is required.

FixNow is designed as a configurable solution that can be adapted and deployed for an individual service business. The current implementation is a working MVP, not a multi-tenant hosted SaaS platform. A customer deployment requires configuration of the Telegram bot, local AI runtime and model, n8n workflow, Google Sheets destination, and manager notification channel.

## 2. Business Problem

Small and growing appliance repair businesses often receive customer inquiries through informal messaging channels. When the initial intake process is handled manually, teams may experience:

- Repetitive work when reading messages and extracting basic request details.
- Inconsistent categorization and prioritization of incoming requests.
- Missing appliance, contact, or problem information.
- Delays while managers clarify incomplete requests.
- Fragmented records across conversations and spreadsheets.
- Difficulty identifying complaints, uncertain requests, or messages that need human attention.

FixNow addresses the initial intake and routing stage. It structures incoming information and gives the service team a more consistent starting point for handling each request.

## 3. Product Objectives

The business objectives of FixNow are to:

1. Provide a consistent Telegram-based entry point for customer service requests.
2. Use AI to classify customer inquiries and extract relevant information into a defined data structure.
3. Identify when more information is needed and ask focused clarification questions.
4. Apply deterministic rules to identify requests that require human review.
5. Preserve conversations and completed requests locally while waiting for external delivery.
6. Deliver completed request records to a centralized Google Sheets register through n8n.
7. Reduce duplicate records by using a stable request identifier.
8. Notify the manager when a request has been flagged for human review.
9. Provide customers with an acknowledgement that distinguishes between a request being queued and being delivered to the service workflow.

## 4. Target Users and Stakeholders

| Stakeholder | Role and responsibility |
|---|---|
| Customer | Sends a text-based appliance repair inquiry through the Telegram bot and responds to clarification questions. |
| Service manager | Reviews requests in the shared register and receives Telegram notifications for cases requiring human attention. |
| Business owner | Owns the service process, defines operating rules, and oversees the use of FixNow. |
| System operator / implementer | Configures the Telegram bot, Ollama model, environment variables, n8n workflow, Google Sheets destination, and deployment environment. |
| FixNow application | Maintains conversations, invokes AI analysis, validates results, applies business rules, and manages the outgoing request queue. |
| External automation services | n8n and Google Sheets receive and store completed request records; Telegram delivers customer and manager messages. |

## 5. Current Business Process (AS-IS)

The assumed manual intake process typically involves:

1. A customer contacts the business with an appliance-related question or problem.
2. A manager or service employee reads the message.
3. The employee determines the request category and urgency.
4. The employee identifies the appliance and extracts the available customer and problem details.
5. The employee asks follow-up questions if information is missing.
6. The employee records the request in a spreadsheet or another tracking tool.
7. The employee decides whether the case requires additional review or action.

The degree of manual work and the tools used vary by business. This AS-IS description is a target-process assumption, not a measured assessment of a specific repair company.

## 6. Proposed Business Process (TO-BE)

With FixNow, the initial intake process works as follows:

1. A customer sends a text message to the business's Telegram bot.
2. The Python application loads or creates the customer's conversation and assigns or reuses a stable request ID.
3. The application sends the conversation to the configured Ollama model for structured analysis.
4. The model proposes the request category, priority, appliance type, problem description, available customer details, confidence, risk assessment, and whether clarification is needed.
5. Pydantic validates the structured AI result. The application applies deterministic business rules to decide whether to ask a clarification question or submit the request for processing.
6. When important information is missing, the bot can ask up to two clarification questions while preserving the conversation in SQLite.
7. When the request is ready for submission, the application stores the outgoing payload in the SQLite Outbox before attempting external delivery.
8. The Outbox worker sends the request to the authenticated n8n production webhook. Failed HTTP or connection attempts are recorded and scheduled for retry.
9. The n8n workflow validates required fields and checks the request ID against the Google Sheets register. A request already present is acknowledged as a duplicate rather than appended again.
10. A new valid request is appended to the Google Sheets register.
11. If the payload indicates that human review is required, n8n sends a Telegram notification to the manager.
12. After a successful webhook response, the application marks the Outbox item as delivered, removes the associated completed conversation, and sends the customer a delivery confirmation through Telegram.
13. If a customer does not answer a clarification question within 24 hours, the scheduled expiry check forwards the saved request for human review.

The process automates initial intake and routing. The service team remains responsible for customer follow-up, repair decisions, scheduling, pricing, and service delivery.

## 7. MVP Scope and Functional Capabilities

| ID | Capability | Current implementation |
|---|---|---|
| BR-01 | Telegram customer channel | Receives text messages and supports `/start` and `/cancel` commands. |
| BR-02 | AI request analysis | Uses the configured Ollama model to produce structured request analysis. |
| BR-03 | Data extraction | Extracts available customer name, contact information, appliance type, and problem description. Missing values may remain empty; the system must not invent them. |
| BR-04 | Request classification | Assigns one of the supported request categories. |
| BR-05 | Priority assessment | Provides a preliminary High, Medium, or Low priority and a reason when available. |
| BR-06 | Clarification dialogue | Asks relevant follow-up questions when important information is missing, with a maximum of two clarification questions per conversation. |
| BR-07 | Human-review routing | Uses deterministic business rules to flag complaints, possible risks, uncertain results, unresolved requests, and other cases requiring human attention. |
| BR-08 | Conversation persistence | Stores conversation messages, request identifiers, clarification state, and the latest AI analysis snapshot in SQLite. |
| BR-09 | Reliable outbound queue | Stores completed request payloads in SQLite before external transmission and schedules retries after delivery failures. |
| BR-10 | n8n integration | Sends request payloads to a production webhook protected by header authentication. |
| BR-11 | Duplicate protection | Uses the stable request ID to identify a request already present in the Google Sheets register. |
| BR-12 | Request register | Appends accepted requests to the configured Google Sheets worksheet. |
| BR-13 | Manager notification | Sends a Telegram notification through n8n when `human_review_required` is true. It is not intended to notify the manager for every routine request. |
| BR-14 | Customer acknowledgement | Confirms that a request has been queued and sends a further confirmation after successful delivery to the service workflow. |
| BR-15 | Incomplete-conversation handling | Checks for unanswered clarification questions older than 24 hours and submits the saved case for human review. |

### 7.1 Supported Request Categories

The current application supports the following categories:

1. **Repair Request** — a request to repair an appliance.
2. **Repair Status** — an inquiry about the status of an existing repair.
3. **Pricing Inquiry** — a question about service pricing.
4. **General Inquiry** — a general question related to the service.
5. **Complaint** — a customer complaint.
6. **Other / Unknown** — a request that does not fit the supported categories or cannot be classified reliably.

### 7.2 Supported Priority Levels

The AI analysis uses three preliminary priority levels:

- **High** — the conversation indicates that the request may require prompt attention.
- **Medium** — a standard request without sufficient evidence for High or Low priority.
- **Low** — a non-urgent or informational request when supported by the available context.

Priority is an AI-generated assessment intended to assist intake. It is not a binding service-level commitment or a substitute for the manager's judgement.

### 7.3 Human-Review Rules

The current Python business rules require human review in cases including:

- A request classified as **Complaint**.
- A potential safety risk, or an AI result that does not explicitly rule out risk.
- Missing clarification assessment or a clarification question that cannot be provided when one is required.
- An unresolved clarification after the configured maximum of two questions.
- A request classified as **Other / Unknown** after clarification has not resolved the uncertainty.
- A **Repair Request** without a problem description.
- Missing AI confidence or confidence below the current threshold of `0.65`.
- An unanswered clarification question that has remained open for more than 24 hours; the scheduled expiry handler submits the saved case for human review.

These rules are enforced in Python and are separate from the AI model's suggested classification. The current manager notification is issued by the n8n workflow when the submitted payload has `human_review_required = true`.

## 8. Business Data and Record-Keeping

The current Google Sheets register contains the following logical fields:

| Field | Purpose |
|---|---|
| Date | Date and time when the request record is created in the workflow. |
| Customer | Customer name, when provided or extracted. |
| Contact | Contact information, when provided or extracted. |
| Category | One of the supported request categories. |
| Priority | Preliminary AI-assessed priority. |
| Appliance | Appliance type, when identified. |
| Problem | Customer's problem description, when available. |
| Human Review | Indicates whether the request requires human review. |
| Status | Initial workflow status; new records are created with `New`. |
| Telegram User ID | Telegram user identifier associated with the conversation. |
| Request ID | Stable identifier used to correlate and deduplicate the request. |

SQLite is used for application-side conversation state and the Outbox. The Google Sheets register is the shared operational request list in the current MVP; it is not a full CRM or repair management database.

## 9. Business Rules and Operating Principles

1. Customer intake is currently text-based and uses Telegram as the supported channel.
2. Each completed request is associated with a stable request ID.
3. AI output must conform to the application's structured Pydantic schema before it is used.
4. The application must not invent missing names, contact details, appliance details, or problem descriptions.
5. The application controls the clarification limit; the current limit is two questions.
6. Human-review decisions are made by Python business rules, not solely by the AI model.
7. A completed request is stored in the local Outbox before the application attempts delivery to n8n.
8. Delivery failures are retained in the Outbox and scheduled for retry using the configured retry-delay sequence.
9. The n8n workflow checks the request ID before appending a new row to Google Sheets.
10. Manager notifications are intended for requests flagged for human review, not for every routine request.
11. AI priority and extracted information are preliminary assistance. The service team remains responsible for decisions and customer commitments.
12. FixNow must not independently promise a final repair price, repair timeline, diagnosis, or repair outcome.

## 10. Expected Business Benefits and Evaluation Metrics

FixNow is intended to provide the following operational benefits:

- Less repetitive manual work during initial request intake.
- More consistent request categorization and information capture.
- Earlier identification of missing information and cases requiring human attention.
- A centralized register of incoming requests.
- Reduced risk of duplicate records when the same request is delivered more than once.
- Better resilience to temporary webhook or network failures through persistent delivery retries.

The following metrics can be used during a pilot deployment:

| KPI | Definition / measurement approach |
|---|---|
| Intake completion rate | Share of initiated customer conversations that reach a submitted request or an explicit human-review handoff. |
| Classification quality | Share of sampled requests whose category is judged correct by a human reviewer. |
| Extraction quality | Share of sampled records whose available customer and appliance details are accurately captured. |
| Clarification rate | Share of requests for which FixNow asks at least one follow-up question. |
| Human-review rate | Share of submitted requests with `human_review_required = true`. |
| Delivery success rate | Share of Outbox requests eventually marked as delivered. |
| Delivery time | Time between adding a request to the Outbox and marking it delivered. |
| Duplicate prevention | Number of repeated submissions prevented from creating an additional Google Sheets row. |

No numerical performance, accuracy, time-saving, or ROI targets are claimed in this document. Baselines and targets should be established using representative data during a client pilot.

## 11. Assumptions, Dependencies, and Constraints

### 11.1 Assumptions

- The business uses Telegram as the customer-facing intake channel.
- A manager or service employee is available to review flagged requests.
- Google Sheets is an acceptable request register for the initial deployment.
- Customer requests are primarily text-based.
- The business is willing to configure and operate the required external services.

### 11.2 Technical Dependencies

- A Python runtime and the FixNow application environment.
- Telegram Bot API access and a configured bot token.
- Ollama running on the application host or another reachable host, with the selected model available.
- SQLite storage accessible to the application.
- An n8n workflow with the production webhook activated and configured for header authentication.
- A Google Sheets document and worksheet configured for the FixNow request fields.
- A Telegram manager chat and valid n8n Telegram credentials for review notifications.
- Network access to Telegram and the n8n webhook.

### 11.3 Constraints

- The current customer interface is Telegram; other messaging platforms are not included.
- The current AI runtime is Ollama; the model and host are configurable through environment variables.
- The current request register is Google Sheets.
- The current application is designed for a single configured business deployment, not multi-tenant SaaS operation.
- The system depends on the availability and correct configuration of Telegram, Ollama, n8n, and Google Sheets.
- The current product does not include a separate web administration dashboard or manager-facing status-control interface.
- Operational availability, throughput, and concurrent-user capacity have not been established through load testing.

## 12. Out of Scope

The following capabilities are not part of the current MVP:

- Online appointment or technician scheduling.
- Payment processing, invoicing, or refunds.
- Full CRM functionality or customer account management.
- Automatic technician assignment or dispatch optimization.
- Voice message, image, or video analysis.
- Website chatbot or additional messaging channels.
- Automated repair diagnosis or step-by-step repair instructions.
- Automated final price quotations or binding service-time estimates.
- Manager status changes through Telegram inline buttons.
- Analytics dashboards and automated KPI reporting.
- Multi-tenant SaaS account management, subscription billing, or centralized hosted infrastructure.

These capabilities may be evaluated as future enhancements after the core intake workflow has been deployed and validated with a business.

## 13. Risks and Mitigations

| Risk | Potential impact | Current or proposed mitigation |
|---|---|---|
| Incorrect AI classification or extraction | Inaccurate request record or routing | Structured schema validation, deterministic rules, and human review for uncertain cases. |
| Potential safety issue is not recognized | A request needing urgent attention may be treated as routine | Human-review rule when risk is detected or not explicitly ruled out; business procedures must define emergency handling. |
| Incomplete customer information | The service team may not have enough information to proceed | Clarification dialogue with a maximum of two questions; unresolved cases are routed for human review. |
| Ollama or model unavailable | New messages cannot be analyzed | Preserve the conversation where possible, log the processing failure, and restore the local AI service. A separate durable AI-processing queue is not currently part of the MVP. |
| Telegram unavailable | Customers or managers may not receive messages | External service availability is a deployment dependency; monitor application and workflow errors. |
| n8n webhook or network unavailable | Completed requests may not reach Google Sheets immediately | Persistent SQLite Outbox with retry scheduling. |
| Google Sheets operation fails | Request is not written to the shared register | n8n returns an unsuccessful HTTP response for the invalid branch; the Outbox retains unsuccessful deliveries for retry. Other workflow failures should be monitored in n8n. |
| Duplicate webhook delivery | Duplicate request rows | Stable request ID and duplicate lookup in the n8n workflow. |
| Manager notification fails | A flagged request may not receive immediate human attention | Notification is issued by n8n after the request is appended; notification delivery depends on Telegram and n8n. A separate durable manager-notification retry queue is not currently implemented. |
| Configuration or credential error | Integration failure or unauthorized access | Keep secrets in environment configuration, use the protected webhook credential, and validate deployment settings before go-live. |
| Local host unavailable | Bot, local AI analysis, and scheduled jobs stop | Run the application on a reliably available host for client deployment; the current MVP does not provide managed hosting or automatic failover. |

## 14. Acceptance Criteria

A deployment can be accepted for an initial pilot when the following criteria have been verified in the target environment:

1. The Telegram bot starts and receives text messages.
2. The configured Ollama model returns structured analysis accepted by the Pydantic schema.
3. The system assigns a supported category and, when available, a preliminary priority.
4. Missing information can trigger relevant clarification questions, with no more than two questions in one conversation.
5. The conversation and latest analysis snapshot persist in SQLite across application restarts.
6. Business rules flag complaints, potential risks, uncertain results, unresolved requests, and other configured cases for human review.
7. Completed requests are saved to the SQLite Outbox before external transmission.
8. The authenticated n8n production webhook accepts a valid request and the Google Sheets register receives the expected fields.
9. Repeating the same request ID does not create an additional Google Sheets row.
10. A request flagged for human review triggers the configured manager Telegram notification.
11. A successful delivery results in the Outbox item being marked delivered and the customer receiving the delivery confirmation.
12. A failed webhook or connection attempt leaves the request pending and schedules a retry.
13. An unanswered clarification older than 24 hours is submitted for human review.
14. The deployment documentation identifies all required services, configuration variables, and operational responsibilities.

Acceptance should be recorded against the actual target deployment. The existence of these criteria does not by itself constitute a formal customer acceptance or a measured production service-level guarantee.

## 15. Future Product Opportunities

Potential extensions, subject to client demand and validation, include:

- Additional customer channels such as a website chat interface.
- CRM or field-service management integrations.
- Manager-facing request status updates and operational dashboards.
- Appointment scheduling and technician assignment.
- Voice and image-based intake.
- Business-specific categories, priorities, and escalation policies.
- Reporting and KPI dashboards.
- Deployment profiles for multiple businesses.

Future features should be prioritized based on customer requirements and should not be represented as current FixNow capabilities until implemented and tested.

---

**Document:** FixNow Business Requirements Document
**Version:** 1.1
**Status:** MVP baseline — implementation-aligned
**Prepared for:** Product documentation and client deployment planning

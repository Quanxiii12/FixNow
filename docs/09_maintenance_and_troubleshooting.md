# FixNow — Maintenance and Troubleshooting Guide

**Document Version:** 1.0
**Document Status:** Operational Maintenance Guide
**Product:** FixNow — AI-Powered Appliance Repair Request Management System
**Deployment Model:** Single-Business Application Deployment
**Last Updated:** December 2, 2026

---

## 1. Purpose

This document describes the maintenance, monitoring, troubleshooting, backup, recovery, and update procedures for a FixNow deployment.

It is intended for developers, deployment engineers, and business operators responsible for keeping the application and its integrations operational.

FixNow consists of several independently configured components:

- Python application.
- Telegram Bot API integration.
- Ollama inference runtime and language model.
- SQLite database.
- Persistent Outbox delivery worker.
- n8n workflow.
- Google Sheets request register.
- Telegram manager notification integration.

Failures may occur at different points in this architecture. Maintenance procedures must distinguish between application processing, AI inference, local data persistence, external request delivery, and notification delivery.

The guide focuses on the current MVP implementation. It does not assume centralized monitoring, automatic failover, or managed infrastructure that is not included in the product.

## 2. Operational Architecture

### 2.1. Application Responsibilities

The Python application is responsible for:

- Receiving Telegram updates.
- Managing customer conversations.
- Requesting AI analysis from Ollama.
- Validating structured AI responses.
- Applying deterministic business rules.
- Storing conversations in SQLite.
- Saving completed requests in the Outbox.
- Delivering pending requests to n8n.
- Scheduling retries after delivery failures.
- Checking for expired clarification conversations.
- Sending customer delivery confirmations.

### 2.2. External Service Responsibilities

| Service | Operational Responsibility |
|---|---|
| Telegram Bot API | Customer messaging and manager communication. |
| Ollama | Local AI model inference. |
| SQLite | Local conversation and delivery persistence. |
| n8n Cloud | Webhook processing and external integration execution. |
| Google Sheets | Shared operational request register. |
| Telegram through n8n | Manager notifications for requests requiring human review. |

### 2.3. Application Dependencies

The following dependencies must be available for normal operation:

1. Python application host.
2. Telegram API connectivity.
3. Running Ollama service and installed model.
4. Writable SQLite database location.
5. Active production n8n webhook.
6. Valid n8n Header Auth credential.
7. Working Google Sheets credentials.
8. Valid Telegram credentials for manager notifications.

The Python application and its scheduled background jobs stop when the application process stops.

## 3. Routine Maintenance

### 3.1. Daily Operational Checks

The operator should periodically verify:

- The Python application is running.
- The Telegram bot responds to incoming messages.
- Ollama is available.
- The Outbox worker is processing pending requests.
- Recent requests appear in Google Sheets.
- Manager notifications are being received when required.
- No persistent integration failures are visible in application or n8n logs.

These checks are operational recommendations. The current MVP does not provide an automated health dashboard or centralized monitoring service.

### 3.2. Weekly Maintenance

Recommended weekly activities:

- Review the Python application output for repeated errors.
- Inspect n8n execution history for failed workflow executions.
- Review unresolved Outbox delivery issues.
- Verify that the Google Sheets register is receiving new records.
- Check available disk space.
- Review database and backup storage growth.
- Confirm that Telegram and n8n credentials remain valid.
- Verify that Ollama can load the configured model.

### 3.3. Monthly Maintenance

Recommended monthly activities:

- Review Python dependencies for required security and compatibility updates.
- Review the configured AI model and its availability.
- Validate a sample of AI-generated request classifications.
- Review business-review rules with the service owner.
- Confirm database backup and restore procedures.
- Review access permissions for customer information.
- Review n8n workflow configuration.
- Remove obsolete test data according to the agreed retention policy.

Updates to dependencies, models, or business rules must be tested before they are applied to a live customer deployment.

## 4. Application Startup and Shutdown

### 4.1. Start FixNow

Navigate to the project root and activate the virtual environment.

macOS / Linux:

```bash
source .venv/bin/activate
```

Start the application:

```bash
python main.py
```

Alternatively, use the project interpreter directly:

```bash
./.venv/bin/python main.py
```

The application initializes SQLite, registers Telegram handlers, schedules its background jobs, and starts Telegram polling.

Expected startup output includes:

```text
Overdue conversation checker scheduled: every 5 minutes.
FixNow Telegram bot is running...
```

### 4.2. Scheduled Background Jobs

The current application runs two recurring background jobs.

| Job | Interval | Initial Delay |
|---|---:|---:|
| Expired conversation checker | 300 seconds | 300 seconds |
| Outbox delivery worker | 60 seconds | 10 seconds |

The expired conversation checker identifies unanswered clarification requests older than 24 hours.

The Outbox worker retrieves eligible pending requests and attempts external delivery.

Both jobs run inside the Telegram application process. They are not independent services.

### 4.3. Stop FixNow

In the terminal running the application, press:

`Ctrl + C`

Allow the process to shut down normally.

Avoid forcefully terminating the process while it is handling a database operation.

### 4.4. Single-Instance Requirement

The current deployment assumes one active Python application instance for a given Telegram bot and SQLite database.

Do not start multiple application instances against the same deployment.

The current implementation does not include distributed worker leasing or multi-instance coordination.

## 5. Monitoring and Operational Observability

### 5.1. Python Application Output

The current application uses console output for important operational events.

Examples include:

- Application startup.
- Expired conversation processing.
- New requests added to the Outbox.
- Successful Outbox delivery.
- Failed HTTP delivery.
- Failed network connection.
- Customer notification errors.
- Processing exceptions.

The current application does not provide a dedicated centralized logging platform.

When investigating an issue, preserve the relevant terminal output, including the error message and request ID where available.

Do not share bot tokens, webhook authentication secrets, customer contact information, or complete private conversation histories in public support channels.

### 5.2. n8n Execution History

The n8n execution history is the primary place to investigate external workflow behavior.

Inspect it when:

- A webhook request fails.
- A Google Sheets operation fails.
- A duplicate check produces an unexpected result.
- A manager notification is not received.
- The workflow returns an unexpected HTTP response.

Review individual node results to identify the stage at which execution failed.

### 5.3. Google Sheets Register

Google Sheets provides the business-facing view of accepted requests.

Operational checks should include:

- Recent request records are present.
- Request IDs are populated.
- Customer and appliance information is mapped correctly.
- Human Review values are correct.
- New records receive the initial `New` status.
- Duplicate requests do not create additional rows.

### 5.4. SQLite Operational State

SQLite stores application-side state.

The main database is:

`data/fixnow.db`

The current database contains two main operational entities:

- `conversations`
- `outbox`

The database should be treated as application state and customer-sensitive data, not as a disposable cache.

Pending Outbox records must not be deleted to clear an integration problem.

## 6. Outbox Monitoring and Recovery

### 6.1. Outbox Request States

The current Outbox implementation uses:

| State | Meaning |
|---|---|
| `pending` | The request has not yet been successfully delivered according to the worker. |
| `delivered` | The webhook returned a successful HTTP response and the worker marked the request delivered. |

The Outbox stores:

- Request ID.
- Customer Telegram identifiers.
- Webhook payload.
- Customer confirmation message.
- Delivery status.
- Attempt count.
- Next retry timestamp.
- Last error.
- Creation and update timestamps.
- Delivery timestamp.

### 6.2. Retry Schedule

The current retry delay sequence is:

| Failed Attempt | Delay |
|---|---:|
| 1 | 1 minute |
| 2 | 5 minutes |
| 3 | 15 minutes |
| 4 | 30 minutes |
| 5 | 60 minutes |
| 6 | 180 minutes |
| 7 and subsequent attempts | 360 minutes |

The retry schedule is implemented in the SQLite storage layer.

There is no permanent maximum number of attempts in the current implementation.

### 6.3. Investigating a Pending Request

When a request remains pending:

1. Identify the request ID.
2. Inspect the Outbox error information.
3. Check the next retry timestamp.
4. Verify the production webhook URL.
5. Verify the Header Auth credential.
6. Inspect n8n execution history.
7. Confirm that the Google Sheets integration is operational.
8. Allow the worker to retry after the underlying issue is corrected.

A pending request should remain in SQLite until its state is properly resolved.

### 6.4. Recovering a Failed Delivery

Recommended recovery procedure:

1. Identify the failed integration component.
2. Restore the required service or configuration.
3. Confirm that the production webhook is reachable.
4. Verify that the authentication secret matches.
5. Allow the Outbox worker to process the eligible request again.
6. Verify that the request appears in Google Sheets.
7. Confirm that the Outbox item is marked delivered.
8. Verify the customer delivery confirmation.

Manual deletion or modification of Outbox records is not a recommended recovery method.

### 6.5. Duplicate Delivery Protection

The Outbox uses the stable request ID to prevent duplicate local entries.

The n8n workflow independently searches Google Sheets for the same request ID before appending a new row.

For an existing request, the workflow returns:

```json
{
  "status": "already_saved"
}
```

The workflow avoids creating another Google Sheets row for the same request ID.

This design supports retry-based delivery with duplicate protection. It is not a distributed exactly-once transaction system.

### 6.6. Delivery and Notification Are Separate

Successful request registration and successful Telegram notification are separate operational outcomes.

The current n8n workflow appends the request and then evaluates the human-review condition.

If manager notification fails after the append:

- The Google Sheets record may already exist.
- The manager notification may not have been delivered.
- The issue should be inspected in n8n execution history.
- The current system does not provide a separate persistent manager-notification retry queue.

The same distinction applies to the customer delivery confirmation. A customer notification failure does not reverse a successful webhook delivery.

## 7. AI and Ollama Troubleshooting

### 7.1. Ollama Service Unavailable

**Symptoms:**

- AI analysis cannot be completed.
- The application logs a connection or inference error.
- The customer request does not proceed through normal analysis.

**Possible causes:**

- Ollama is not running.
- The configured host is incorrect.
- The local service is unavailable.
- The host does not have sufficient resources.

**Recommended actions:**

1. Verify that Ollama is running.
2. Inspect the configured `OLLAMA_HOST`.
3. Check the installed model list.
4. Start or restart Ollama if necessary.
5. Submit a controlled test message.

Check installed models:

```bash
ollama list
```

### 7.2. Configured Model Not Found

**Symptoms:**

- Ollama cannot locate the configured model.
- AI inference fails before generating a response.

**Recommended actions:**

1. Inspect `OLLAMA_MODEL` in `.env`.
2. Verify that the model identifier is correct.
3. Download the required model.

Example:

```bash
ollama pull qwen3.5:2b-q4_K_M
```

4. Verify availability:

```bash
ollama list
```

### 7.3. Invalid AI JSON Response

**Symptoms:**

- AI output cannot be parsed.
- Pydantic validation fails.
- Required structured fields are missing or invalid.

**Recommended actions:**

1. Inspect the application error output.
2. Check the model and prompt configuration.
3. Verify the expected `RequestAnalysis` structure.
4. Test the prompt with a controlled conversation.
5. Confirm that the model returns valid structured output.
6. Re-test classification and clarification behavior after any prompt or model change.

Invalid AI output must not be treated as a valid completed request.

### 7.4. Incorrect Request Classification

**Symptoms:**

- A request is assigned an unexpected category.
- Priority assessment is inconsistent.
- The model extracts information that the customer did not provide.

**Recommended actions:**

1. Review the conversation context.
2. Inspect the AI analysis.
3. Check the prompt instructions.
4. Verify the schema and allowed values.
5. Review the deterministic business rules.
6. Test with several representative customer messages.

Changes should be evaluated against multiple request categories, not just one example.

### 7.5. Clarification Problems

**Symptoms:**

- The bot asks an irrelevant question.
- The bot repeats a previous question.
- The clarification flow does not complete.
- The request remains incomplete.

**Recommended actions:**

1. Review the stored conversation context.
2. Check the clarification counter.
3. Review the latest analysis snapshot.
4. Inspect the clarification instructions.
5. Verify that the configured maximum of two questions is respected.
6. Confirm that unresolved requests are routed for human review.

## 8. Telegram Troubleshooting

### 8.1. Bot Does Not Start

**Possible causes:**

- Missing or invalid Telegram bot token.
- Revoked credentials.
- Network connectivity failure.
- Another application instance already polling with the same bot token.

**Recommended actions:**

1. Verify that `TELEGRAM_BOT_TOKEN` exists in the local environment.
2. Check the token through Telegram bot administration.
3. Ensure that the bot has not been revoked.
4. Confirm that no other FixNow instance is polling with the same token.
5. Restart the application.

Never include the actual token in troubleshooting logs or support messages.

### 8.2. Customer Messages Are Not Received

Check:

- Whether FixNow is running.
- Whether Telegram authentication succeeded.
- Whether the bot is accessible.
- Whether another process is polling the same bot.
- The Python application output.

### 8.3. Customer Does Not Receive Confirmation

For a queued request, verify that the application created the Outbox record.

For a delivered request, verify:

- The Outbox status.
- The customer chat ID.
- Telegram message delivery errors.
- The application output.

A successful external request registration does not guarantee that the subsequent Telegram confirmation was delivered.

### 8.4. Manager Notification Is Missing

Inspect the n8n workflow.

Verify:

- The incoming request has `human_review_required = true`.
- The `Human Review Required?` node follows the true branch.
- The `Notify Manager` node has valid credentials.
- The manager chat destination is correct.
- The bot can send messages to the manager group.
- The n8n execution history does not show a Telegram error.

## 9. n8n Troubleshooting

### 9.1. HTTP 401 or 403

**Possible causes:**

- Header Auth credential mismatch.
- Missing authentication header.
- Incorrect header name.
- Credential not assigned to the webhook.

**Recommended actions:**

1. Verify the Header Auth credential.
2. Confirm that the header name is `X-FixNow-Token`.
3. Confirm that the same secret is configured in Python.
4. Verify that the `Receive Request` node uses the correct credential.
5. Retry a controlled request after correcting the settings.

### 9.2. HTTP 404

**Possible causes:**

- Incorrect webhook path.
- Workflow not activated.
- Test webhook URL used instead of the production URL.
- Incorrect n8n host.

**Recommended actions:**

1. Open the production webhook settings.
2. Verify the webhook path.
3. Confirm that the workflow is active.
4. Copy the actual production URL.
5. Update `N8N_WEBHOOK_URL`.
6. Restart FixNow if required.
7. Allow a pending request to retry.

Do not use the test webhook URL as the production endpoint.

### 9.3. HTTP 400

A 400 response indicates that the current workflow rejected the incoming request through its invalid branch.

The current `Has Required Fields` node checks:

- `request_category` is not empty.
- `human_review_required` exists.

Inspect the incoming payload and confirm that both conditions are satisfied.

The Outbox worker treats HTTP 400 as an unsuccessful delivery and retains the request for retry.

Correct the underlying payload or application issue before allowing further retries.

### 9.4. Google Sheets Operation Failure

**Possible causes:**

- Invalid Google Sheets credentials.
- Spreadsheet permission changes.
- Incorrect worksheet selection.
- Missing or renamed columns.
- Incorrect request ID lookup.
- Append node configuration errors.

**Recommended actions:**

1. Open the failed n8n execution.
2. Identify the failing Google Sheets node.
3. Verify spreadsheet access.
4. Inspect the selected worksheet.
5. Verify the column names.
6. Confirm the request ID lookup.
7. Re-test with a controlled request.

The current Request ID column name includes a trailing space:

`Request ID `

The spreadsheet header and n8n expressions must remain consistent.

### 9.5. Duplicate Lookup Behaves Incorrectly

The duplicate protection depends on the request ID returned from Google Sheets.

Verify that:

- The lookup column is correct.
- The incoming request ID is not empty.
- The output field name is `Request ID `.
- The IF node references the correct field.
- The lookup node has its configured output behavior.

Do not normalize the trailing space in only one node.

### 9.6. Manager Notification Node Failure

If the request has been appended but the Telegram node fails:

- Preserve the existing Google Sheets request.
- Inspect the Telegram node execution error.
- Verify credentials and chat permissions.
- Confirm whether the notification was delivered.
- Arrange manual manager follow-up if required.

Do not assume the Outbox will automatically retry the manager notification independently.

## 10. Database Maintenance

### 10.1. Database Location

Current SQLite database:

`data/fixnow.db`

The database stores active conversations and Outbox state.

It must be treated as sensitive application data.

### 10.2. Backup Procedure

Before database maintenance, updates, or migration:

1. Stop the Python application.
2. Confirm that the application process has exited.
3. Copy the database file to a secure backup location.
4. Record the backup date.
5. Restrict access to the backup.
6. Restart the application after the maintenance operation is complete.

Example on macOS / Linux:

```bash
mkdir -p backups
cp data/fixnow.db "backups/fixnow-$(date +%Y%m%d-%H%M%S).db"
```

This simple file-copy procedure assumes the application has been stopped.

Do not copy an actively changing database as though it were a guaranteed consistent backup.

### 10.3. Database Restoration

To restore a backup:

1. Stop the Python application.
2. Preserve a copy of the current database.
3. Identify the intended backup.
4. Restore the selected database file to `data/fixnow.db`.
5. Verify file permissions.
6. Restart the application.
7. Confirm that the application can initialize and read the database.

Example restoration command:

```bash
cp backups/<BACKUP_FILE>.db data/fixnow.db
```

Replace the placeholder with the selected backup filename.

A database restored from an older backup may not contain the most recent conversations or Outbox records.

Review the impact before restoring over the current database.

### 10.4. Data Retention

The current MVP does not implement a complete configurable data-retention policy.

The business owner must define:

- Conversation retention period.
- Request history retention period.
- Database backup retention.
- Backup deletion procedure.
- Customer data access and deletion procedures.

Data retention requirements should be considered before production deployment.

## 11. n8n Workflow Maintenance

### 11.1. Export Workflow Backups

Before modifying the workflow:

1. Open the current FixNow workflow.
2. Export the workflow JSON.
3. Store the export in a secure backup location.
4. Record the workflow version or export date.
5. Apply the intended change.
6. Test all affected branches.
7. Publish the verified workflow.

### 11.2. Workflow Regression Checks

After workflow changes, verify:

- Valid request registration.
- Invalid payload response.
- Duplicate request handling.
- Correct Google Sheets field mapping.
- Manager notification for review-required requests.
- No manager notification for routine requests.
- Correct HTTP response bodies and status codes.

### 11.3. Credential Maintenance

When rotating a Google Sheets or Telegram credential:

1. Create or update the target n8n credential.
2. Assign it to the appropriate node.
3. Verify the node connection.
4. Execute a controlled test.
5. Inspect the workflow execution result.

Do not distribute workflow exports containing active credentials or sensitive deployment references.

## 12. Application Update Procedure

Application updates should follow a controlled process.

### 12.1. Before Updating

1. Confirm that the current application is healthy.
2. Review pending Outbox records.
3. Stop the Python process.
4. Back up the SQLite database.
5. Back up the current n8n workflow.
6. Preserve the current environment configuration.
7. Record the application version being replaced.

### 12.2. Apply the Update

1. Obtain the updated source code.
2. Review changes to Python modules.
3. Review dependency changes.
4. Install or update the required packages.
5. Preserve the existing `.env` file.
6. Apply any required database migration.
7. Update the n8n workflow only when the release requires it.

Do not replace an existing customer `.env` file with a template during an update.

### 12.3. Post-Update Verification

1. Start the application.
2. Verify startup messages.
3. Confirm Ollama availability.
4. Confirm Telegram connectivity.
5. Submit a controlled customer request.
6. Verify Google Sheets registration.
7. Verify duplicate protection.
8. Verify human-review routing.
9. Verify Outbox delivery.
10. Inspect error logs.

### 12.4. Rollback

If an update causes a critical issue:

1. Stop the application.
2. Preserve the current failed database and logs for investigation.
3. Restore the previously working source version.
4. Restore a compatible database backup if necessary.
5. Restore the previous n8n workflow if it was changed.
6. Restore the previous application configuration.
7. Start the application.
8. Verify basic request processing and pending Outbox state.

Database rollback must be handled carefully because a newer application may have changed the database schema.

## 13. Security and Incident Handling

### 13.1. Credential Exposure

If a Telegram bot token or n8n authentication secret is exposed:

1. Identify the affected credential.
2. Generate a replacement credential.
3. Update the relevant Telegram or n8n configuration.
4. Update the Python environment.
5. Restart the application if required.
6. Verify the integration.
7. Revoke the old credential.
8. Review recent external service activity where available.

Do not rely only on removing the exposed value from a source file. An exposed active credential must be rotated.

### 13.2. Customer Data Exposure

If customer information is accidentally exposed:

- Restrict access to the affected file or service.
- Preserve relevant incident details.
- Identify which information may have been exposed.
- Inform the responsible business owner.
- Follow the business's applicable incident response and data protection procedures.
- Rotate affected credentials if necessary.

### 13.3. Unexpected Request Behavior

If a request is incorrectly categorized, routed, or stored:

1. Identify the request ID.
2. Review the original customer conversation through authorized access.
3. Inspect the AI analysis snapshot where available.
4. Review the applicable Python business rule.
5. Inspect the Outbox payload.
6. Review n8n execution history.
7. Verify the Google Sheets record.
8. Correct the underlying issue.
9. Execute a controlled regression test.

Avoid modifying production records without preserving the original state and obtaining appropriate business authorization.

## 14. Operational Limitations

The current MVP has the following maintenance and reliability limitations:

1. There is no centralized monitoring dashboard.
2. Application logging is primarily console-based.
3. The application does not provide distributed worker coordination.
4. A single Python application instance is assumed.
5. AI processing does not use a separate persistent job queue.
6. Manager notifications do not have a dedicated persistent retry queue.
7. Customer confirmation messages do not have a separate persistent retry queue.
8. The Outbox uses retry scheduling but does not implement a separate dead-letter queue.
9. The application does not provide automatic host failover.
10. Database backup and retention procedures must be established by the deployment operator.
11. The application has not been validated against formal availability or recovery-time targets.

These limitations must be considered when defining operational responsibilities for a client deployment.

## 15. Operational Best Practices

Recommended practices for maintaining FixNow:

- Keep only one application instance active for the current deployment.
- Keep the application host available during business operating hours or continuously, according to the agreed service model.
- Keep Ollama and the configured model available.
- Monitor pending Outbox records and repeated delivery errors.
- Inspect failed n8n executions.
- Back up SQLite before updates and maintenance.
- Back up n8n workflows before modifying them.
- Protect environment files and credentials.
- Keep software dependencies under version control.
- Test AI prompt and model changes.
- Verify business rules after application updates.
- Document client-specific configuration.
- Establish data retention and backup policies.
- Test recovery procedures rather than assuming backups are valid.

## 16. Maintenance Responsibility Matrix

| Activity | Application Operator | Business Owner | Developer |
|---|---|---|---|
| Start and stop FixNow | Responsible | Informed | Support |
| Monitor application output | Responsible | Informed | Support |
| Maintain Ollama availability | Responsible | Informed | Support |
| Review manager notifications | Support | Responsible | Support |
| Maintain customer Telegram bot | Responsible | Informed | Support |
| Maintain Google Sheets access | Responsible | Informed | Support |
| Review business rules | Support | Responsible | Implement changes |
| Rotate integration credentials | Responsible | Approves | Support |
| Update Python application | Support | Informed | Responsible |
| Modify n8n workflow | Support | Approves business changes | Responsible |
| Establish data retention | Support | Responsible | Implement if required |
| Database backup and restoration | Responsible | Informed | Support |

The exact assignment of responsibilities must be agreed upon for each client deployment.

## 17. Maintenance Readiness Checklist

### Application

- [ ] Python application starts successfully.
- [ ] Telegram polling is operational.
- [ ] Ollama service is reachable.
- [ ] Configured model is available.
- [ ] SQLite database is accessible.
- [ ] Background jobs are running.
- [ ] No repeated application errors are present.

### Delivery

- [ ] Outbox worker is processing eligible requests.
- [ ] Failed deliveries are recorded.
- [ ] Retry scheduling is functioning.
- [ ] Production webhook is reachable.
- [ ] Authentication is valid.
- [ ] Google Sheets registration is working.
- [ ] Duplicate protection is working.

### Notifications

- [ ] Customer delivery confirmations are working.
- [ ] Human-review requests trigger manager notifications.
- [ ] Manager Telegram credentials are valid.
- [ ] Failed notification executions can be identified in n8n.

### Data Protection

- [ ] SQLite backup exists.
- [ ] Backup restoration procedure is documented.
- [ ] Environment secrets are protected.
- [ ] Database access is restricted.
- [ ] Google Sheets access is restricted.
- [ ] Data retention responsibilities are defined.

---

## 18. Operational Support Statement

FixNow provides a modular application architecture and documented integration procedures to support maintenance and client-specific deployment.

Operational reliability depends on the availability and correct configuration of the Python host, Ollama runtime, Telegram, n8n, and Google Sheets.

The current MVP includes persistent Outbox delivery and duplicate protection, but it does not provide managed hosting, automatic failover, centralized monitoring, or guaranteed service-level availability.

Each business deployment should establish its own monitoring, backup, credential-management, support, and data-retention procedures.

---

**Document:** FixNow Maintenance and Troubleshooting Guide
**Version:** 1.0
**Status:** Operational Maintenance Guide
**Product:** FixNow — AI-Powered Appliance Repair Request Management System

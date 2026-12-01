# FixNow — Test Plan and Execution Report

**Document Version:** 1.2
**Document Status:** Executed MVP Test Report
**Product:** FixNow — AI-Powered Appliance Repair Request Management System
**Testing Type:** Automated Unit Testing, Component Testing, Manual Testing, and Production Integration Testing
**Test Environment:** macOS, Python 3.14.7, Ollama, Telegram, SQLite, n8n Cloud, Google Sheets
**Last Updated:** December 2, 2026

---

## 1. Executive Summary

This document describes the testing strategy and records the verification results for the FixNow MVP.

Testing covers the major application components, including structured AI data validation, deterministic business rules, clarification processing, SQLite persistence, Outbox delivery, and external workflow integration.

The current automated test suite contains **57 tests across five test modules**.

All 57 automated tests passed during the recorded test execution.

The complete Python application and test suite also passed the Python compilation check using `compileall`.

In addition to automated testing, the project owner performed manual scenario testing and verified the principal production integration flow.

The production workflow has demonstrated the following behavior:

- Telegram receives customer inquiries.
- Python processes conversations and obtains structured AI analysis.
- Business rules determine whether human review is required.
- Completed requests are persisted in SQLite before external delivery.
- The Outbox worker submits requests to the production n8n webhook.
- New requests are registered in Google Sheets.
- Requests requiring human review trigger manager Telegram notifications.
- Customers receive delivery confirmations.
- Repeated request IDs are recognized by the production workflow.
- Failed delivery attempts remain available for retry.

The report distinguishes between automated test results, component-level mock tests, manually verified scenarios, and known testing gaps.

Passing the current suite does not constitute formal security certification, load testing, or a guarantee of high-availability production operation.

## 2. Testing Objectives

The testing process aims to verify that FixNow:

1. Validates structured AI analysis before using it.
2. Rejects unsupported request categories and priority values.
3. Enforces deterministic human-review rules.
4. Handles clarification questions consistently.
5. Maintains the configured clarification limit.
6. Preserves conversation and request state in SQLite.
7. Prevents duplicate Outbox entries.
8. Schedules retry attempts after unsuccessful delivery.
9. Marks successfully delivered requests correctly.
10. Handles HTTP and network failures without reporting false delivery success.
11. Separates request delivery status from customer notification status.
12. Integrates correctly with the production n8n workflow.
13. Prevents duplicate Google Sheets records using stable request IDs.
14. Supports the complete customer request intake and routing process.

## 3. Testing Scope

### 3.1. Included Components

| Component | Testing Scope |
|---|---|
| Pydantic Schemas | Required fields, optional fields, supported values, confidence boundaries, and invalid input rejection. |
| Business Rules | Complaints, risks, missing assessments, confidence thresholds, clarification exhaustion, and human-review decisions. |
| Request Processor | Clarification generation, question normalization, repeated question handling, action selection, and clarification limits. |
| SQLite Storage | Conversation persistence, request IDs, analysis snapshots, expiration queries, and conversation deletion. |
| Outbox Storage | Request persistence, duplicate prevention, pending request retrieval, retry scheduling, and delivery state transitions. |
| Outbox Delivery Worker | HTTP success, HTTP errors, connection errors, missing configuration, and customer notification failures. |
| Telegram Bot | Manual customer interaction and application commands. |
| Ollama | Manual AI processing and request classification scenarios. |
| n8n Cloud | Production webhook authentication, validation, duplicate detection, and workflow execution. |
| Google Sheets | Production request registration and field mapping. |
| Manager Notifications | Conditional Telegram notifications. |

### 3.2. Out of Scope

The following areas are not fully covered by the current automated test suite:

- Multi-tenant SaaS operation.
- Large-scale concurrent-user testing.
- High-availability and automatic failover testing.
- Full security penetration testing.
- Payment processing.
- Appointment scheduling.
- Technician dispatch.
- Full CRM lifecycle management.
- Manager status updates through Telegram inline buttons.
- Voice, image, and video processing.

## 4. Test Environment

The recorded development and test environment consists of:

| Component | Configuration |
|---|---|
| Operating System | macOS |
| Hardware | MacBook Pro with Apple M2 |
| Python | Python 3.14.7 |
| Development Environment | PyCharm |
| Python Environment | Project virtual environment |
| AI Runtime | Local Ollama |
| AI Model | Configured Qwen model |
| Application Database | SQLite |
| Messaging Platform | Telegram Bot API |
| Automation Platform | n8n Cloud |
| Production Webhook | Authenticated FixNow production webhook |
| Operational Register | Google Sheets |
| HTTP Client | HTTPX |
| Data Validation | Pydantic |
| Automated Testing Framework | Python `unittest` |

The automated tests use Python's built-in `unittest` framework.

The storage tests use temporary SQLite databases. They do not operate on the production or development database at `data/fixnow.db`.

External HTTP and Telegram interactions in the Outbox worker unit tests are simulated using controlled test doubles and mocks.

Production integration results are recorded separately from isolated automated tests.

## 5. Test Result Classification

The following classifications are used:

| Status | Meaning |
|---|---|
| PASS — Automated | Automated test executed successfully. |
| PASS — Production Verified | Directly verified against the configured production integration. |
| PASS — Manual | Successfully completed during user-led manual scenario testing. |
| PASS — Mocked | Verified using controlled mocks or isolated component tests. |
| NOT RUN | No sufficient execution evidence is recorded. |
| NOT APPLICABLE | Outside the current MVP scope. |
| BLOCKED | A known dependency prevents execution. |

A test passing with mocks confirms the behavior of the isolated component under the simulated conditions. It does not prove that every external service will behave identically in production.

## 6. Automated Test Results

### 6.1. Summary

The automated test suite contains 57 tests across five modules.

<badge color="success">57 / 57 PASSED</badge>

| Test Module | Test Count | Passed | Failed |
|---|---:|---:|---:|
| `tests/test_schemas.py` | 7 | 7 | 0 |
| `tests/test_business_rules.py` | 13 | 13 | 0 |
| `tests/test_processor.py` | 16 | 16 | 0 |
| `tests/test_storage.py` | 15 | 15 | 0 |
| `tests/test_outbox_delivery.py` | 6 | 6 | 0 |
| **Total** | **57** | **57** | **0** |

### 6.2. Schema Validation Tests

**Module:** `tests/test_schemas.py`
**Result:** 7/7 PASS

| Test | Verification |
|---|---|
| `test_valid_request_analysis` | A valid request analysis is accepted. |
| `test_optional_fields_can_be_empty` | Optional request fields can be omitted. |
| `test_invalid_category_is_rejected` | Unsupported request categories are rejected. |
| `test_invalid_priority_is_rejected` | Unsupported priority values are rejected. |
| `test_confidence_out_of_range_is_rejected` | Confidence values outside the permitted range are rejected. |
| `test_confidence_boundary_values_are_valid` | Confidence boundary values 0.0 and 1.0 are accepted. |
| `test_missing_request_category_is_rejected` | A missing required request category is rejected. |

The tests verify the actual `RequestAnalysis` Pydantic model.

They do not require a live Ollama request.

### 6.3. Business Rule Tests

**Module:** `tests/test_business_rules.py`
**Result:** 13/13 PASS

| Test | Verification |
|---|---|
| `test_valid_request_does_not_require_review` | A complete, sufficiently confident request does not require review. |
| `test_complaint_requires_review` | Complaint requests require human review. |
| `test_detected_risk_requires_review` | A detected risk requires human review. |
| `test_missing_risk_assessment_requires_review` | Missing risk assessment requires human review. |
| `test_missing_clarification_assessment_requires_review` | Missing clarification assessment requires human review. |
| `test_valid_clarification_does_not_require_review_yet` | A valid available clarification can continue without immediate review. |
| `test_exhausted_clarification_requires_review` | Exhausted clarification requires human review. |
| `test_missing_clarification_question_requires_review` | Missing clarification question when needed requires human review. |
| `test_unknown_category_requires_review` | Unknown request categories require human review. |
| `test_repair_without_problem_description_requires_review` | Repair requests without a problem description require human review. |
| `test_missing_confidence_requires_review` | Missing AI confidence requires human review. |
| `test_low_confidence_requires_review` | Confidence below the configured threshold requires human review. |
| `test_confidence_at_threshold_does_not_require_review` | Confidence of exactly 0.65 does not trigger the low-confidence rule. |

These tests verify deterministic Python business rules independently of model inference.

### 6.4. Request Processor Tests

**Module:** `tests/test_processor.py`
**Result:** 16/16 PASS

| Test | Verification |
|---|---|
| `test_normalize_question` | Clarification question normalization. |
| `test_get_single_question_keeps_first_question` | Multiple questions are reduced to the first question. |
| `test_get_single_question_adds_question_mark` | Missing question punctuation is normalized. |
| `test_empty_question_returns_none` | Empty clarification input returns no question. |
| `test_first_repair_question_asks_for_appliance` | Missing appliance information triggers an appliance question. |
| `test_first_repair_question_asks_about_problem` | Known appliance with an unclear problem triggers a problem question. |
| `test_second_repair_question_uses_ai_question` | A relevant second clarification question can be used. |
| `test_repeated_ai_question_uses_fallback` | Repeated AI-generated questions are replaced with a fallback. |
| `test_other_category_uses_ai_question` | Other request categories can use the generated clarification question. |
| `test_other_category_uses_fallback_for_repeated_question` | Repeated questions in other categories use a fallback. |
| `test_maximum_clarification_questions_is_two` | The current clarification limit is two. |
| `test_invalid_clarification_count_is_rejected` | Invalid clarification counters are rejected. |
| `test_valid_clarification_returns_ask_action` | Valid clarification produces the `ask_clarification` action. |
| `test_complete_request_returns_submit_action` | A complete request produces the `submit_request` action. |
| `test_exhausted_clarification_requires_human_review` | Exhausted clarification results in request submission for human review. |
| `test_complaint_is_submitted_for_human_review` | Complaint handling bypasses further clarification and submits for review. |

The request processing tests use mocked AI processing, so they do not depend on the Ollama service or a specific model response.

### 6.5. SQLite and Outbox Storage Tests

**Module:** `tests/test_storage.py`
**Result:** 15/15 PASS

| Test | Verification |
|---|---|
| `test_new_conversation_gets_stable_request_id` | New conversations receive stable request IDs. |
| `test_conversation_persists_analysis_snapshot` | Latest AI analysis snapshots persist. |
| `test_delete_conversation` | Conversation deletion works as expected. |
| `test_expired_conversations_require_unanswered_question` | Expiration queries return conversations with unanswered questions. |
| `test_invalid_expiration_period_is_rejected` | Invalid expiration periods are rejected. |
| `test_outbox_enqueue_and_retrieve` | New Outbox requests can be saved and retrieved. |
| `test_duplicate_outbox_request_does_not_overwrite_original` | Duplicate request IDs do not create or overwrite Outbox records. |
| `test_pending_outbox_returns_saved_requests` | Pending requests are retrieved within the configured batch limit. |
| `test_invalid_outbox_limit_is_rejected` | Invalid Outbox batch limits are rejected. |
| `test_failed_delivery_increments_attempt_and_schedules_retry` | Failed attempts increment the counter and schedule a retry. |
| `test_long_error_message_is_truncated` | Stored error messages are limited to the configured length. |
| `test_unknown_request_cannot_be_marked_failed` | Unknown request IDs cannot be marked as failed. |
| `test_successful_delivery_marks_outbox_and_deletes_conversation` | Successful delivery updates Outbox state and removes the associated conversation. |
| `test_delivered_request_cannot_be_delivered_twice` | Repeated delivery completion is rejected. |
| `test_unknown_request_cannot_be_marked_delivered` | Unknown request IDs cannot be marked as delivered. |

The tests use temporary database files through a patched database path.

The actual `data/fixnow.db` database is not modified.

### 6.6. HTTP Outbox Worker Tests

**Module:** `tests/test_outbox_delivery.py`
**Result:** 6/6 PASS

| Test | Verification |
|---|---|
| `test_successful_delivery` | Successful HTTP delivery, request completion, and customer notification. |
| `test_http_error_keeps_request_pending` | HTTP errors are recorded and the request is not marked delivered. |
| `test_connection_error_keeps_request_pending` | Connection failures are recorded without false delivery confirmation. |
| `test_customer_notification_failure_does_not_reverse_delivery` | Telegram customer notification failure does not reverse successful external delivery. |
| `test_missing_configuration_stops_delivery` | Missing integration configuration prevents delivery attempts. |
| `test_empty_outbox_does_not_make_http_request` | An empty Outbox does not initiate an HTTP request. |

External HTTP and Telegram calls are simulated.

These tests verify the worker's behavior under controlled responses and errors, not the availability of real external services.

## 7. Running the Automated Test Suite

### 7.1. Run All Tests

From the project root:

```bash
./.venv/bin/python -m unittest discover -s tests -v
```

The recorded full-suite result is:

```text
Ran 57 tests

OK
```

### 7.2. Run an Individual Test Module

Schema tests:

```bash
./.venv/bin/python -m unittest tests.test_schemas -v
```

Business rule tests:

```bash
./.venv/bin/python -m unittest tests.test_business_rules -v
```

Processor tests:

```bash
./.venv/bin/python -m unittest tests.test_processor -v
```

Storage tests:

```bash
./.venv/bin/python -m unittest tests.test_storage -v
```

Outbox worker tests:

```bash
./.venv/bin/python -m unittest tests.test_outbox_delivery -v
```

### 7.3. Run Python Compilation Check

The project can be checked for Python syntax and compilation errors using:

```bash
./.venv/bin/python -m compileall -q app main.py tests
```

Recorded result:

**PASS — Completed without compilation errors.**

## 8. Manual Functional Testing

The project owner performed manual testing through the configured Telegram bot.

The following areas were included in the reported scenario testing:

| Area | Reported Result |
|---|---|
| Customer message intake | PASS — Manual |
| AI request analysis | PASS — Manual |
| Request categorization | PASS — Manual |
| Clarification dialogue | PASS — Manual |
| Conversation context preservation | PASS — Manual |
| Request registration | PASS — Manual |
| Human-review routing | PASS — Manual |
| Manager Telegram notifications | PASS — Manual |

The user confirmed that multiple scenarios were tested successfully and that requests, records, and manager notifications worked as expected.

The exact number of individual manual test executions and their transcripts were not retained.

## 9. Production Integration Verification

The following integration results were directly verified in the configured production environment.

### 9.1. Production Request Delivery

A real request was queued in SQLite and initially encountered HTTP 404 failures while the test endpoint was configured.

After switching to the published production webhook and configuring the matching Header Auth credential:

- The Outbox worker successfully delivered the request.
- The Outbox item was marked `delivered`.
- The request appeared in Google Sheets.
- The customer received the Telegram confirmation.
- The production integration was confirmed operational.

This verified the combined Python, SQLite, Outbox, n8n, Google Sheets, and customer Telegram delivery path.

### 9.2. Production Authentication

The production webhook authentication was checked using the configured `X-FixNow-Token` header.

The production request returned HTTP 200.

The authentication test passed.

### 9.3. Production Duplicate Protection

A repeat submission using an existing request ID returned:

```text
HTTP STATUS: 200
RESPONSE: {"status":"already_saved"}
PRODUCTION AUTHENTICATION: OK
PRODUCTION DUPLICATE PROTECTION: OK
```

This confirms that the production webhook recognized the existing request ID.

The duplicate response did not create an additional request row.

## 10. Additional Resilience Verification

The Outbox storage and worker tests provide isolated verification of delivery recovery behavior.

Verified scenarios include:

- Successful HTTP response.
- HTTP 400 response.
- Connection failure.
- Pending status preservation.
- Retry timestamp scheduling.
- Failed attempt counting.
- Error message truncation.
- Conversation preservation after delivery failure.
- Conversation cleanup after successful delivery.
- Customer notification failure after successful external delivery.
- Duplicate Outbox enqueue prevention.

During real integration setup, failed requests were retained in the Outbox after unsuccessful test endpoint attempts and were later delivered successfully through the production endpoint.

## 11. Remaining Testing Gaps

The following areas have not been independently documented as completed tests:

| Area | Status |
|---|---|
| Full application restart with pending Outbox records | NOT RUN |
| Ollama service unavailability | NOT RUN |
| Malformed AI JSON returned by a live model | NOT RUN |
| Dedicated Google Sheets API failure simulation | NOT RUN |
| Manager Telegram notification failure and recovery | NOT RUN |
| Concurrent multi-user stress testing | NOT RUN |
| Large-scale throughput and sustained-load testing | NOT RUN |
| Full security penetration testing | NOT RUN |
| Automated end-to-end testing against every live external integration | NOT RUN |

These gaps do not invalidate the 57 passing automated tests. They define areas requiring further testing before broader production reliability claims can be made.

## 12. Known Testing Boundaries

### 12.1. Mocked External Dependencies

The Outbox worker tests use mock HTTP responses and a simulated Telegram bot.

They verify the worker's internal behavior but do not prove that Telegram or n8n will always be reachable.

### 12.2. AI Processing

The processor tests mock the AI analysis function.

The Pydantic schema tests validate expected structures independently of a live language model.

Actual model quality and inference performance remain dependent on the configured Ollama model and deployment hardware.

### 12.3. SQLite

Storage tests use temporary SQLite databases.

The production and development database files are not changed during the automated test suite.

### 12.4. Delivery Semantics

The Outbox worker currently treats successful HTTP status as delivery success.

It does not independently validate the response JSON status.

The current design uses persistent retries and request-ID duplicate protection. It is not a distributed exactly-once transaction system.

### 12.5. Notification Delivery

Request registration and manager notification are separate workflow outcomes.

A successful webhook response confirms the request registration operation but does not independently guarantee that the manager Telegram notification was delivered.

## 13. Acceptance Assessment

The current MVP has passed its 57-test automated suite and the Python compilation check.

The configured production environment has also demonstrated the core request registration and duplicate protection behavior.

The system is suitable for continued client deployment preparation and a controlled business pilot, subject to:

- Target-environment installation verification.
- Client-specific credential configuration.
- Backup and data-retention procedures.
- Review of the remaining testing gaps.
- Clear agreement on operational support responsibilities.

The current results do not establish formal security certification, performance benchmarks, high availability, or a contractual service-level guarantee.

## 14. Final Testing Assessment

FixNow has demonstrated a working AI-assisted request intake and external registration workflow.

The current test coverage verifies several of the most important engineering properties:

- Structured data validation.
- Deterministic escalation rules.
- Controlled clarification behavior.
- Stable request identification.
- Persistent local storage.
- Duplicate Outbox prevention.
- Retry scheduling.
- Delivery completion handling.
- HTTP and connection failure handling.
- Separation of request delivery from customer notification.

The recorded automated test result is:

**57 tests passed, 0 failures.**

The complete Python compilation check also completed successfully.

Together with the reported manual scenario testing and production integration verification, these results provide a documented testing baseline for the FixNow MVP.

---

**Document:** FixNow Test Plan and Execution Report
**Version:** 1.2
**Status:** Executed MVP Test Report
**Automated Test Result:** 57 Passed / 0 Failed
**Compilation Check:** Passed
**Product:** FixNow — AI-Powered Appliance Repair Request Management System

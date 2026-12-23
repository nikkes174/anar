# Spec Delta

## Purpose

Определяет долговечную очередь для платежной сверки, сроков резервов и уведомлений. Фоновые операции продолжаются и безопасно восстанавливаются независимо от процесса API.

## ADDED Requirements

### Requirement: Critical jobs are durable and deduplicated
The system SHALL persist critical background jobs with an idempotency key and SHALL create them atomically with their business event or through a transactional outbox.

#### Scenario: API restarts after scheduling a job
- **WHEN** the API commits an order event and then restarts before a worker handles its job
- **THEN** the job remains available for processing after restart

### Requirement: Workers claim jobs with bounded leases
The worker SHALL claim ready jobs transactionally, use a bounded lease, and reclaim abandoned jobs after a process stops.

#### Scenario: Worker stops while holding a job
- **WHEN** a worker stops before completing a claimed job
- **THEN** another worker can claim the job after its lease expires

#### Scenario: Worker performs a network call
- **WHEN** a job requires Telegram or payment-provider network access
- **THEN** the database claim is committed before the network call and is not held open during that call

### Requirement: Retries are bounded and safe
The worker SHALL apply delayed backoff, maximum attempts and idempotent handlers for transient failures.

#### Scenario: External service is temporarily unavailable
- **WHEN** Telegram, YooKassa or the network returns a transient failure
- **THEN** the job is retried later within its configured attempt limit and the error is recorded

#### Scenario: Completed job is delivered again
- **WHEN** a duplicate or late job with an already-completed idempotency key is claimed
- **THEN** it does not repeat a completed business effect or confirmed delivery

### Requirement: Stale reminders are not sent
The worker SHALL recheck current appointment/program state and due time before sending a reminder, and SHALL record Telegram delivery failures for administrators.

#### Scenario: Worker recovers after missed reminders
- **WHEN** the process restarts after a reminder's appointment was canceled, moved or became too old to notify
- **THEN** the stale reminder is canceled rather than sent

#### Scenario: Bot cannot deliver a message
- **WHEN** a client blocks the bot or Telegram rejects a delivery
- **THEN** the worker stores a neutral delivery error for the administrator without logging personal details

### Requirement: Notifications remain neutral and optional
The system SHALL send only non-sensitive operational messages and SHALL respect a client's choice to disable optional organizational notifications.

#### Scenario: Optional notifications are disabled
- **WHEN** a client disables optional notifications
- **THEN** the worker suppresses those messages while preserving mandatory payment and booking state

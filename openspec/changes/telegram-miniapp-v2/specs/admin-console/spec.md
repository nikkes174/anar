# Spec Delta

## Purpose

Определяет защищённое административное управление клиентами, расписанием, услугами, платежами и сопровождением. Административные решения проверяются сервером и попадают в журнал аудита.

## ADDED Requirements

### Requirement: Administrative operations require an owner role
Every administrative endpoint SHALL require an active server-side administrator session and an authorized role.

#### Scenario: Ordinary client calls an administrative API
- **WHEN** an authenticated client without an administrator role calls an administrative endpoint
- **THEN** the API rejects the operation and changes no data

#### Scenario: Administrator session expires
- **WHEN** an administrator uses an expired or revoked session
- **THEN** the API rejects the request and requires a new authorized login

### Requirement: Administrators can manage the operational lifecycle
The administrative interface SHALL expose the overview, client, request, schedule, service, program, material, payment, settings and action-log functions specified by the technical assignment.

#### Scenario: Administrator changes a service or slot
- **WHEN** an authorized administrator publishes a service or creates, closes, moves or cancels a slot
- **THEN** the server validates conflicts, saves the action and updates shared availability

#### Scenario: Administrator changes an accompaniment program
- **WHEN** an administrator starts, pauses, resumes or completes a program
- **THEN** the server applies period rules and preserves prior tasks, dates and pause history

### Requirement: Payment status cannot be manually marked successful
The administrative interface SHALL permit reconciliation and provider-backed full or partial refunds but SHALL not let an administrator fabricate a successful payment.

#### Scenario: Administrator requests a refund
- **WHEN** an authorized administrator submits a refund within the confirmed refundable balance
- **THEN** the provider-backed refund attempt and its result are stored as immutable financial events

### Requirement: Administrative actions are auditable
The system SHALL record actor, action, target, time and safe before/after values for administrative changes to prices, schedule, payments, grants, program periods, consent versions and exports.

#### Scenario: Administrator changes a client's access
- **WHEN** an administrator makes an authorized access or schedule decision
- **THEN** the action is recorded with the actor and target without storing medical information

### Requirement: Analytics expose commercial data only
The administrative dashboard SHALL report confirmed receipts, confirmed refunds, orders, bookings, programs, renewals and source attribution without labeling cash flow as profit.

#### Scenario: Owner exports financial data
- **WHEN** an authorized owner requests a CSV export
- **THEN** it contains only commercial identifiers, dates, statuses, sources, amounts and refunds, without medical or unnecessary patient details

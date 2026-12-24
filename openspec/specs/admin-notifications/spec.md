# admin-notifications Specification

## Purpose

Определяет доставку организационных уведомлений администраторам после того, как оплата консультации подтверждена и запись закреплена за клиентом.

## Requirements

### Requirement: Optional administrator recipients
The system SHALL read administrator Telegram recipients from optional `ADM_IDS`, accepting comma-separated Telegram IDs, and SHALL allow payment and booking confirmation when the value is absent or empty.

#### Scenario: Several recipients are configured
- **WHEN** `ADM_IDS` contains `123456789,987654321`
- **THEN** the system SHALL configure both Telegram IDs as independent recipients

#### Scenario: No recipients are configured
- **WHEN** `ADM_IDS` is absent or empty
- **THEN** payment and booking confirmation SHALL complete without creating a Telegram delivery or failing the worker job

### Requirement: Notify administrators after a paid consultation is booked
The system SHALL enqueue an idempotent administrator notification in the same transaction that confirms a successfully paid consultation booking.

#### Scenario: Payment succeeds and consultation is booked
- **WHEN** the provider confirms payment and the consultation reservation is confirmed as booked
- **THEN** a durable administrator notification job SHALL be committed with the payment and booking state

#### Scenario: Consultation has not been paid
- **WHEN** an order only has an unpaid reservation
- **THEN** no administrator notification about a confirmed consultation SHALL be sent

#### Scenario: A successful payment webhook is repeated
- **WHEN** the same successful provider payment is verified again
- **THEN** the system SHALL not create or deliver a duplicate administrator notification

### Requirement: Consultation notification content
The system SHALL send each administrator the confirmed appointment details in the clinic timezone and SHALL exclude medical information.

#### Scenario: Administrator receives a confirmed consultation
- **WHEN** an administrator notification job is delivered
- **THEN** the message SHALL contain the client's name, Telegram username, service title, local date and time, amount in rubles, and confirmed payment status
- **AND** SHALL use the existing Mini App Telegram bot
- **AND** SHALL not contain medical information, consultation notes, or patient contact details

### Requirement: Independent administrator delivery and retry
The system SHALL deduplicate deliveries per administrator, continue sending to other administrators when one delivery has a retryable error, and retry only recipients without a confirmed delivery.

#### Scenario: One administrator temporarily cannot receive a message
- **WHEN** Telegram reports a retryable delivery error for one administrator
- **THEN** the system SHALL persist that recipient's retryable delivery state, attempt the other configured recipients, and retry the job later
- **AND** already sent recipients SHALL not receive a duplicate

#### Scenario: Booking is confirmed while Telegram is unavailable
- **WHEN** sending an administrator notification fails
- **THEN** the committed payment and consultation booking SHALL remain unchanged

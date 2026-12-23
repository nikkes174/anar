# Spec Delta

## Purpose

Описывает публикацию услуг, атомарную запись и оплату. Mini App, публичный сайт и админка используют единое расписание и не могут подтвердить пересекающиеся записи.

## ADDED Requirements

### Requirement: Published service prices are authoritative
The API SHALL return only published service terms and SHALL derive an order price from the current server-side service version.

#### Scenario: Price is fixed at order creation
- **WHEN** a client creates an order for a published service
- **THEN** the order stores the current amount, currency and service terms version

#### Scenario: Service price changes later
- **WHEN** an administrator changes a service price after an order exists
- **THEN** the existing order retains its original amount and terms version

### Requirement: Shared availability contains only free windows
The API SHALL return only future, published and unoccupied availability without exposing another client's identity or booking details.

#### Scenario: Unpaid visitor requests a calendar
- **WHEN** an authenticated Mini App client or the existing site requests availability
- **THEN** both entry points read the same calendar and receive the same free windows

### Requirement: Reservations are atomic and expire safely
The system SHALL reserve a selected interval for a bounded time and SHALL prevent concurrent reservations or confirmed bookings from overlapping.

#### Scenario: Two clients reserve one interval concurrently
- **WHEN** two transactions try to reserve the same or overlapping interval
- **THEN** at most one reservation succeeds and the losing client is told to refresh availability

#### Scenario: Reservation expires with uncertain payment
- **WHEN** a reservation expires while its payment state is unknown
- **THEN** the slot remains protected until provider reconciliation resolves the payment

### Requirement: A paid order confirms a still-available booking
The system SHALL confirm a reserved booking only after provider-confirmed payment and SHALL retain a paid order if the interval is no longer available.

#### Scenario: Payment succeeds for a valid reservation
- **WHEN** a provider-confirmed successful payment belongs to an unexpired reservation
- **THEN** the order and consultation are committed once and the client is granted access

#### Scenario: Payment succeeds after the slot was occupied
- **WHEN** provider confirmation arrives after the interval was released and booked by another client
- **THEN** the paid order and access remain recorded, no second booking is created, and an administrator reconciliation task is queued

### Requirement: Payment attempts are idempotent and provider verified
The system SHALL reuse an eligible payment attempt and SHALL accept success only after verifying the provider object, shop, amount, currency, order and external payment identifier.

#### Scenario: Client repeats payment creation
- **WHEN** a client retries an order with an eligible payment attempt
- **THEN** the API returns that attempt instead of creating a duplicate provider payment

#### Scenario: User returns from payment page
- **WHEN** a client opens the configured return URL before the provider confirms success
- **THEN** the order remains pending and cabinet access is not granted

#### Scenario: Duplicate or forged webhook
- **WHEN** a webhook is repeated, stale, forged or mismatched to the order
- **THEN** it cannot grant access, confirm a booking or create duplicate financial effects

### Requirement: Financial events and refunds preserve history
The system SHALL retain payment and refund events independently of the current order state and SHALL not allow manual success without provider confirmation.

#### Scenario: Confirmed refund arrives more than once
- **WHEN** the same refund notification is delivered repeatedly
- **THEN** one refund event is recorded and totals and access are updated at most once

### Requirement: The legacy site uses the shared calendar
The existing public booking and administrative entry points SHALL use the same source of availability and booking constraints as the Mini App.

#### Scenario: Existing site books a window
- **WHEN** a visitor creates or an administrator changes a booking through the existing site
- **THEN** the change is applied to the shared calendar and is immediately reflected in the Mini App

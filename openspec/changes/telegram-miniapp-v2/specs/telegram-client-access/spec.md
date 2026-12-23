# Spec Delta

## Purpose

Определяет серверную идентификацию Telegram-клиента и доступ к его профилю и личному кабинету в Mini App. Статус интерфейса и права на данные всегда устанавливает backend.

## ADDED Requirements

### Requirement: Telegram initData establishes the client identity
The API SHALL verify the original Telegram `initData` signature, freshness, replay protection and user identifier before creating a server session.

#### Scenario: Valid Telegram launch
- **WHEN** a client submits fresh, correctly signed `initData`
- **THEN** the API creates or updates only permitted profile fields for the Telegram user and returns a time-limited session

#### Scenario: Invalid or stale Telegram launch
- **WHEN** a client submits altered, expired, replayed or incomplete `initData`
- **THEN** the API rejects the request and reveals no client or booking data

### Requirement: Public access does not require a purchase
The API SHALL expose published services, current prices and free calendar windows to an authenticated Telegram client without requiring a paid order.

#### Scenario: Unpaid client views services and schedule
- **WHEN** an authenticated client without a paid order requests public services or availability
- **THEN** the API returns only published service details and unoccupied windows without patient or booking-owner data

### Requirement: Cabinet access depends on confirmed order grants
The API SHALL grant cabinet access only after a payment is confirmed by the payment provider and committed to the corresponding order.

#### Scenario: Pending or canceled order
- **WHEN** a client has only a creating, pending, canceled or returned-from-provider payment attempt
- **THEN** cabinet endpoints return 403 and the client receives no cabinet navigation data

#### Scenario: Successful payment unlocks cabinet
- **WHEN** a provider-confirmed successful payment is committed
- **THEN** the client may load cabinet tabs without registering again

### Requirement: Protected resources are scoped to the client
Every protected client endpoint SHALL check the session, a valid access grant and ownership of the requested resource.

#### Scenario: Client requests another client's object
- **WHEN** a client changes an object identifier to one owned by another client
- **THEN** the API returns a safe 404 or 403 response without revealing the object's existence or contents

#### Scenario: Consultation purchase does not unlock accompaniment content
- **WHEN** a client has paid for a consultation but has no valid accompaniment grant
- **THEN** accompaniment tasks, check-ins and assigned materials remain inaccessible and their tabs show an empty state

### Requirement: Full refunds revoke only the matching grant
The API SHALL revoke access associated with a fully refunded order while preserving grants from other valid purchases; partial refunds SHALL not alter grants automatically.

#### Scenario: Full refund of one order
- **WHEN** a full refund is confirmed for one order belonging to a client with another valid paid order
- **THEN** only the refunded order's grant is revoked

#### Scenario: Partial refund
- **WHEN** a partial refund is confirmed
- **THEN** the refund and updated financial state are recorded without automatic access revocation

# Spec Delta

## Purpose

Определяет клиентский Mini App для открытия из Telegram, записи и кабинета. Интерфейс продолжает визуальную идентичность сайта и получает разрешённые данные только из API.

## ADDED Requirements

### Requirement: The Mini App guides clients through booking and payment
The Mini App SHALL show public services, prices, free windows, order status and payment state before purchase, and SHALL not imply that an unconfirmed payment succeeded.

#### Scenario: Client has no paid order
- **WHEN** an authenticated client opens the Mini App without a confirmed paid order
- **THEN** the interface shows the public service and booking flow but omits cabinet navigation and private history

#### Scenario: Payment is still pending
- **WHEN** the client returns from the YooKassa page before confirmation
- **THEN** the interface shows a waiting state and refreshes order status through the API

### Requirement: The cabinet navigation follows server access
The Mini App SHALL render the full cabinet only when the server reports an active paid access grant.

#### Scenario: Paid client owns a consultation only
- **WHEN** a client with a consultation grant opens the cabinet
- **THEN** the tabs are available and accompaniment-only tabs show a correct empty state

### Requirement: Mini App preserves the existing DNA background
The Mini App SHALL reuse the site's actual flying DNA animation on every screen as one continuous, non-interactive background layer.

#### Scenario: Client navigates between screens
- **WHEN** the Mini App changes its visible screen
- **THEN** the DNA animation remains mounted and continues without intercepting touch or obscuring controls

#### Scenario: Reduced-motion or constrained mobile device
- **WHEN** reduced motion is requested or the screen is a mobile Telegram WebView
- **THEN** the existing DNA motif is rendered with reduced or bounded animation work while preserving the site's visual identity

### Requirement: The interface is responsive and handles operational states
The Mini App SHALL support compact iOS/Android Telegram WebViews and desktop, respect safe areas and keyboard-driven viewport changes, and show loading, empty, unavailable, error and success states.

#### Scenario: Calendar has no free windows
- **WHEN** the API returns an empty or unavailable schedule
- **THEN** the interface explains that no time is available and offers a safe refresh path

#### Scenario: Network request fails
- **WHEN** a request fails or the connection is lost
- **THEN** the interface shows a retryable error and repeated submission does not create a duplicate order

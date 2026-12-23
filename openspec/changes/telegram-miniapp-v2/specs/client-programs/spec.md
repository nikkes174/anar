# Spec Delta

## Purpose

Определяет персональное сопровождение после отдельного подтверждённого права на услугу. Система хранит организационные задачи и прогресс, не принимает клинические сведения.

## ADDED Requirements

### Requirement: Program periods begin only by an administrator action
The system SHALL start a paid accompaniment period only on an explicit administrator-selected date and SHALL preserve its start, end and pause history.

#### Scenario: Payment precedes program start
- **WHEN** an accompaniment order is paid but an administrator has not started a period
- **THEN** no program day is counted and the client sees the paid service awaiting a start date

#### Scenario: Thirty-day period is paused
- **WHEN** an administrator starts a 30-day period and later pauses it for three full calendar days
- **THEN** day one is the selected start date, the inclusive end date moves by three days, and the pause interval is retained

### Requirement: Program task history is stable
The system SHALL copy task templates into client-specific tasks and retain task changes and completion history.

#### Scenario: Template is edited after assignment
- **WHEN** an administrator changes a template already copied into an active program
- **THEN** assigned tasks remain unchanged unless the administrator explicitly updates them

#### Scenario: Client records a task result
- **WHEN** a client marks a due task done, not done or skipped
- **THEN** the result is stored for that client and appears in the authorized administrator view

### Requirement: Progress uses only due tasks
The system SHALL compute progress from due, non-canceled tasks and SHALL exclude future tasks.

#### Scenario: No due tasks exist
- **WHEN** a client opens progress before any task is due
- **THEN** the system shows a no-data state and does not calculate a misleading percentage

### Requirement: Check-ins and materials are private and non-clinical
The system SHALL restrict check-ins and assigned materials to their owners, serve only published materials, and SHALL not collect medical history or clinical questionnaires.

#### Scenario: Client opens an unpublished or foreign material
- **WHEN** a client requests a material that is unpublished or assigned to another client
- **THEN** the API denies access without exposing the content or a guessable public file URL

#### Scenario: Client submits a check-in
- **WHEN** a client submits the weekly organizational check-in
- **THEN** the API accepts only the approved non-clinical fields and rejects file uploads and clinical intake content

### Requirement: Ended periods preserve history but stop new work
The system SHALL preserve completed program history and materials while preventing new tasks after the period ends.

#### Scenario: Client opens a completed program
- **WHEN** the program end date has passed or an administrator has completed it
- **THEN** history remains visible to the owner and no new active task can be created

# conversation-start Specification

## Purpose

Lets a visitor start a new conversation from one prompt on the main screen and lands them on that conversation's page.

## Requirements

### Requirement: Main screen shows one prompt
The main screen at `/` SHALL show one multiline text field and one submit button, and nothing else that needs input.

#### Scenario: Visitor opens the main screen
- **WHEN** a visitor requests `/`
- **THEN** the page contains one multiline text field and one submit button

### Requirement: Submit creates a conversation
Submitting a non-empty prompt SHALL create a new conversation with a random, unguessable id, record the prompt as the first user message, and start the first assistant run.

#### Scenario: Visitor submits a prompt
- **WHEN** a visitor submits the text "How many drills do we own?"
- **THEN** the system creates a conversation with a new id
- **AND** the conversation holds one user message with that text
- **AND** an assistant run for that conversation starts

#### Scenario: Two conversations have different ids
- **WHEN** two visitors each submit a prompt
- **THEN** the two conversations have different ids

### Requirement: Submit redirects to the conversation page
After creating the conversation, the system SHALL redirect the browser to `/conversations/<id>`.

#### Scenario: Browser lands on the conversation page
- **WHEN** a visitor submits a prompt
- **THEN** the browser URL becomes `/conversations/<id>` for the new conversation
- **AND** the page shows the submitted prompt as a user message

### Requirement: Empty prompt is rejected
The system SHALL not create a conversation for a prompt that is empty or contains only whitespace.

#### Scenario: Visitor submits whitespace
- **WHEN** a visitor submits "   "
- **THEN** no conversation is created
- **AND** the visitor stays on the main screen

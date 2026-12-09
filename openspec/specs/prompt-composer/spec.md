# prompt-composer Specification

## Purpose

Defines how the prompt box behaves on the main screen and on the conversation page, so typing and sending feel like a common chatbot.

## Requirements

### Requirement: Enter sends the prompt
In the prompt box, Enter SHALL submit the form. Shift+Enter SHALL insert a new line and not submit. Enter during text composition by an input method SHALL not submit.

#### Scenario: Enter on the main screen
- **WHEN** a visitor types "How many drills?" on the main screen and presses Enter
- **THEN** the browser lands on `/conversations/<id>` for a new conversation

#### Scenario: Shift+Enter adds a line
- **WHEN** a visitor types "Line one", presses Shift+Enter, and types "Line two"
- **THEN** the prompt box holds "Line one\nLine two"
- **AND** no submit happens

#### Scenario: Enter on a whitespace prompt
- **WHEN** the prompt box holds only whitespace and the visitor presses Enter
- **THEN** no conversation is created and the page stays the same

### Requirement: Prompt box grows with its text
The prompt box SHALL grow in height as lines are added, up to a maximum height. Above that height it SHALL scroll inside.

#### Scenario: Long prompt
- **WHEN** a visitor types ten lines into an empty prompt box
- **THEN** the prompt box is taller than with one line
- **AND** the page does not scroll sideways

### Requirement: Prompt box shows the run state
On the conversation page, while a run is active, the prompt box and its send button SHALL be disabled and the send button SHALL show a spinner. When the run ends, both SHALL be enabled again.

#### Scenario: During a run
- **WHEN** a visitor opens a conversation whose run is active
- **THEN** the prompt box is disabled
- **AND** the send button shows a spinner

#### Scenario: Run ends
- **WHEN** the active run finishes or fails
- **THEN** the prompt box is enabled without a reload

### Requirement: Message length is limited
A message SHALL hold at most 1,000 characters. The prompt box SHALL not accept more. The server SHALL reject a longer message with HTTP 400, create no conversation, and start no run.

#### Scenario: Typing past the limit
- **WHEN** a visitor types 1,200 characters into the prompt box
- **THEN** the prompt box holds the first 1,000

#### Scenario: Long message sent directly
- **WHEN** a client posts a 1,001-character message to `/conversations`
- **THEN** the response status is 400
- **AND** no conversation is created

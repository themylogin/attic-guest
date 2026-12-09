# Spec Delta

## Purpose

Shows a conversation to anyone who has its URL, including live assistant progress and MCP tool calls, and accepts follow-up messages.

## ADDED Requirements

### Requirement: Any conversation is open to anyone
`/conversations/<id>` SHALL render the conversation to any visitor without login. An unknown id SHALL return HTTP 404.

#### Scenario: Visitor opens an existing conversation
- **WHEN** a visitor opens `/conversations/<id>` for an existing conversation in a fresh browser session
- **THEN** the page shows the full conversation

#### Scenario: Visitor opens an unknown id
- **WHEN** a visitor opens `/conversations/<id>` for an id that does not exist
- **THEN** the response status is 404

### Requirement: Page shows stored events in order
The page SHALL list every stored event of the conversation in creation order: user messages, assistant messages, tool calls, tool results, and run failures.

#### Scenario: Reload after a finished run
- **WHEN** a visitor reloads a conversation whose run called one tool and then answered
- **THEN** the page shows the user message, the tool call, the tool result, and the assistant message in that order

### Requirement: Tool calls show name, arguments, and result
Each tool call SHALL show the tool name and its arguments. Each tool result SHALL show the returned content, or the error text when the call failed.

#### Scenario: Tool call rendered
- **WHEN** the assistant calls tool `search_assets` with `{"query": "drill"}`
- **THEN** the page shows `search_assets` and the arguments text
- **AND** after the tool returns, the page shows the result content below the call

### Requirement: Processing state is visible
While a run is active, the page SHALL show a processing indicator. The indicator SHALL disappear when the run finishes or fails.

#### Scenario: Run in progress
- **WHEN** a visitor opens a conversation whose run is active
- **THEN** the page shows a processing indicator

#### Scenario: Run finished
- **WHEN** the run finishes
- **THEN** the processing indicator is no longer shown

### Requirement: New events stream live
The page SHALL receive new events and assistant text without a manual reload. Assistant text SHALL appear while the model produces it.

#### Scenario: Assistant text arrives
- **WHEN** the model produces text for an active run
- **THEN** the text appears on the page within 2 seconds, without a reload

#### Scenario: Reconnect after a lost connection
- **WHEN** the live connection drops and the browser reconnects
- **THEN** the page receives the events it missed, and no event is shown twice

### Requirement: Follow-up messages
The page SHALL have a multiline prompt and a submit button. Submitting a non-empty message SHALL append a user message and start a new assistant run. The prompt SHALL be disabled while a run is active.

#### Scenario: Follow-up after a finished run
- **WHEN** the run is finished and the visitor submits "Where is the red one?"
- **THEN** the page shows the new user message
- **AND** a new assistant run starts and the processing indicator appears

#### Scenario: Follow-up during an active run
- **WHEN** a run is active
- **THEN** the prompt and submit button are disabled

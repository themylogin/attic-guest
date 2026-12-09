# conversation-view Specification

## Purpose

Shows a conversation to anyone who has its URL, including live assistant progress and MCP tool calls, and accepts follow-up messages.

## Requirements

### Requirement: Any conversation is open to anyone
`/conversations/<id>` SHALL render the conversation to any visitor without login. An unknown id SHALL return HTTP 404.

#### Scenario: Visitor opens an existing conversation
- **WHEN** a visitor opens `/conversations/<id>` for an existing conversation in a fresh browser session
- **THEN** the page shows the full conversation

#### Scenario: Visitor opens an unknown id
- **WHEN** a visitor opens `/conversations/<id>` for an id that does not exist
- **THEN** the response status is 404

### Requirement: Page shows stored events in order
The page SHALL list every stored event of the conversation in creation order: user messages, assistant messages, tool calls, tool results, run failures, and limit notices.

#### Scenario: Reload after a finished run
- **WHEN** a visitor reloads a conversation whose run called one tool and then answered
- **THEN** the page shows the user message, the tool call, the tool result, and the assistant message in that order

#### Scenario: Limit notice rendered
- **WHEN** a visitor opens a conversation whose last message was refused by the request limit
- **THEN** the page shows the refused user message, then a warning box with the notice text
- **AND** the prompt box is enabled

### Requirement: Tool calls show name, arguments, and result
Each tool call SHALL show as one row with the tool name, a one-line argument summary, and a status: running, done, or error. Expanding the row SHALL show the full arguments and the result content, or the error text, pretty-printed when they are JSON. Expanded content SHALL have a height limit and scroll inside.

#### Scenario: Tool call rendered
- **WHEN** the assistant calls tool `search_assets` with `{"query": "drill"}`
- **THEN** the page shows a row with `search_assets`, the summary `query: drill`, and the status running
- **AND** after the tool returns, the same row shows the status done

#### Scenario: Row expanded
- **WHEN** a visitor expands a finished tool call row
- **THEN** the row shows the arguments and the result content as indented JSON

#### Scenario: Tool error
- **WHEN** a tool call returns an error
- **THEN** its row shows the status error
- **AND** expanding the row shows the error text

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

### Requirement: Assistant answers render as Markdown
Assistant messages SHALL render Markdown: paragraphs, emphasis, lists, code, tables, links, and images. Images SHALL fit the message width and have a height limit. Raw HTML in the answer SHALL show as text. Links and images with schemes other than http, https, and mailto SHALL not render.

#### Scenario: List in an answer
- **WHEN** the assistant answers "Found:\n\n- **Red drill**\n- Blue drill"
- **THEN** the page shows a list of two items with "Red drill" in bold

#### Scenario: HTML in an answer
- **WHEN** the assistant answers "<script>alert(1)</script>"
- **THEN** the page shows that text literally and runs no script

#### Scenario: Photo in an answer
- **WHEN** the assistant answers "![Red drill](https://attic.example/files/drill.jpg)"
- **THEN** the page shows the image with alt text "Red drill"
- **AND** the image is no wider than the message and no taller than the height limit

### Requirement: Message list follows new content
When new content arrives, the message list SHALL scroll to the bottom if the visitor was at the bottom. If the visitor scrolled up, the list SHALL keep its position.

#### Scenario: Streaming at the bottom
- **WHEN** a visitor watches a run and has not scrolled
- **THEN** the newest content stays visible as it streams in

#### Scenario: Reading history
- **WHEN** a visitor scrolls up during a run
- **THEN** new content does not move the view

### Requirement: Thinking indicator
While a run is active and the model has produced no text since the last event, the page SHALL show a thinking indicator below the last message. The indicator SHALL disappear when text starts or the run ends.

#### Scenario: Waiting for the model
- **WHEN** a run starts and no text has arrived yet
- **THEN** the page shows the thinking indicator

#### Scenario: Text arrives
- **WHEN** the first text of the answer arrives
- **THEN** the thinking indicator disappears and the text shows in its place

### Requirement: Blockquotes render as item cards
A blockquote in an assistant message SHALL render as a card: a colored left border, a tinted background, and rounded corners. Its text SHALL not be italic and SHALL have no added quotation marks. Images inside a card SHALL be at most 192 px tall.

#### Scenario: Card with a photo
- **WHEN** the assistant answers with a blockquote that holds a 600 × 900 px photo, a linked name, and a description
- **THEN** the card shows the photo at most 192 px tall
- **AND** the description text is upright, with no quotation marks before or after it

# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

### Requirement: Assistant answers render as Markdown
Assistant messages SHALL render Markdown: paragraphs, emphasis, lists, code, tables, and links. Raw HTML in the answer SHALL show as text. Links with schemes other than http, https, and mailto SHALL not become links.

#### Scenario: List in an answer
- **WHEN** the assistant answers "Found:\n\n- **Red drill**\n- Blue drill"
- **THEN** the page shows a list of two items with "Red drill" in bold

#### Scenario: HTML in an answer
- **WHEN** the assistant answers "<script>alert(1)</script>"
- **THEN** the page shows that text literally and runs no script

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

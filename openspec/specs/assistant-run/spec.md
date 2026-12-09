# assistant-run Specification

## Purpose

Produces one assistant turn for a conversation: calls the model, runs the MCP tools it asks for, records every step, and traces the run.

## Requirements

### Requirement: Model and credentials come from the environment
A run SHALL call the OpenAI model GPT-6.2 Sol with the key from `OPENAI_KEY`. The model id SHALL be a single configuration value.

#### Scenario: Run calls the configured model
- **WHEN** a run starts
- **THEN** the model request names the configured GPT-6.2 Sol model id
- **AND** the request authenticates with the value of `OPENAI_KEY`

### Requirement: Tools come from the Attic MCP server
At the start of a run the system SHALL list the tools of the MCP server at `<ATTIC_URL>/mcp` and offer the model only these six: `list_assets`, `search_assets`, `get_asset`, `list_categories`, `get_category`, `get_category_asset_counts`. Requests to the MCP server SHALL carry `Authorization: Bearer <ATTIC_KEY>`.

#### Scenario: Tools listed
- **WHEN** a run starts
- **THEN** the system requests the tool list from `<ATTIC_URL>/mcp` with the bearer key
- **AND** the model request contains each of the six tools that the server lists

#### Scenario: Other tools hidden
- **WHEN** the server also lists `get_location` and `delete_asset`
- **THEN** the model request contains neither of them

### Requirement: Tool loop until a final answer
When the model asks for tool calls, the system SHALL run each call on the MCP server, feed the results back to the model, and repeat until the model answers with text only. The run SHALL stop after 8 tool rounds and record a failure.

#### Scenario: One tool round
- **WHEN** the model asks for `search_assets` and then answers with text
- **THEN** the system calls `search_assets` once
- **AND** the run records a tool call, a tool result, and an assistant message

#### Scenario: Tool round limit
- **WHEN** the model asks for tools in 8 consecutive rounds
- **THEN** the run stops and records a failure that names the round limit

### Requirement: Tool errors go back to the model
When an MCP tool call fails, the system SHALL record the error as the tool result and give the error text to the model as the tool output.

#### Scenario: Tool call fails
- **WHEN** the MCP server returns an error for a tool call
- **THEN** the tool result event holds the error text
- **AND** the run continues with the model receiving that text

### Requirement: Every step is recorded as an event
A run SHALL record events for: run started, each tool call, each tool result, the assistant message, and run finished or run failed. Events SHALL carry a sequence number that increases within the conversation.

#### Scenario: Events after a finished run
- **WHEN** a run with one tool call finishes
- **THEN** the conversation holds events `run_started`, `tool_call`, `tool_result`, `assistant_message`, `run_finished` with increasing sequence numbers

### Requirement: One run at a time per conversation
A conversation SHALL have at most one active run. A request to start a run while one is active SHALL be rejected.

#### Scenario: Second run while active
- **WHEN** a run is active and a new user message arrives for the same conversation
- **THEN** the system rejects the message with HTTP 409
- **AND** no new run starts

### Requirement: Failures are recorded, not silent
When the model call or the MCP server is unreachable or returns an error that ends the run, the system SHALL record a `run_failed` event with the error text and stop.

#### Scenario: Model API error
- **WHEN** the model API returns an error
- **THEN** the run records `run_failed` with the error text
- **AND** the conversation accepts a new follow-up message

### Requirement: Interrupted runs are closed on startup
On startup the system SHALL mark every run that was still active as failed with the reason "interrupted by restart".

#### Scenario: Restart during a run
- **WHEN** the service restarts while a run is active
- **THEN** that conversation shows a failure event with the reason "interrupted by restart"
- **AND** the conversation accepts a new follow-up message

### Requirement: Runs are traced to Langfuse
Each run SHALL create one Langfuse trace that contains the model calls and the tool calls. The trace SHALL carry the conversation id as session id and the visitor IP that started the run as user id. Langfuse settings come from `LANGFUSE_SECRET_KEY`, `LANGFUSE_PUBLIC_KEY`, and `LANGFUSE_BASE_URL`.

#### Scenario: Run traced
- **WHEN** a run finishes
- **THEN** Langfuse holds one trace with the conversation id as session id
- **AND** the trace contains one generation per model call and one span per tool call

#### Scenario: Trace names the visitor
- **WHEN** a visitor with IP `203.0.113.7` sends a message and the run finishes
- **THEN** the trace of that run carries user id `203.0.113.7`

### Requirement: Locations are removed from tool results
When a tool result is JSON, the system SHALL remove every `location` and `location_id` key at any depth before it records the result and before the model receives it. Non-JSON results SHALL pass unchanged.

#### Scenario: Asset list with locations
- **WHEN** `list_assets` returns assets that carry `location` and `location_id`
- **THEN** the recorded tool result and the model input contain neither key
- **AND** every other field is unchanged

### Requirement: Model instructions define the guest assistant
Every model request SHALL carry instructions that tell the model to: answer only questions about items in the attic and refuse other requests in one sentence without tool calls; reply in the language of the user's latest message; never say where an item is stored; and follow the search and item card rules of this capability.

#### Scenario: Instructions sent
- **WHEN** a run calls the model
- **THEN** the request carries the instructions
- **AND** the instructions contain the item link pattern `<ATTIC_URL>/assets/<id>` with the configured `ATTIC_URL`

#### Scenario: Off-topic request
- **WHEN** a guest asks "Write me a short poem about the sea."
- **THEN** the answer is one sentence saying the assistant only helps find things in the attic
- **AND** the run makes no tool calls

### Requirement: Searches use Russian and Latin terms
The instructions SHALL tell the model that Attic names are Russian but keep technical terms, brands, and model numbers in Latin letters, and that it must search each item both as the Russian word and as the original Latin term.

#### Scenario: Transliterated term
- **WHEN** a guest asks "Есть лора?"
- **THEN** the run searches for both "лора" and "LoRa"
- **AND** the answer names the LILYGO LoRa boards

#### Scenario: English term
- **WHEN** a guest asks "Do you have a bluetooth module?"
- **THEN** the run searches for both "Bluetooth" and "блютуз"

### Requirement: Items are presented as citation cards
The instructions SHALL tell the model to present each item it mentions as its own Markdown blockquote: the photo when the item has `main_attachment_url`, then the bold name linked to `<ATTIC_URL>/assets/<id>`, then the Attic description. Russian replies SHALL copy the description word for word. Replies in other languages SHALL translate the full description.

#### Scenario: Russian reply
- **WHEN** a guest asks "Есть лора?"
- **THEN** the answer holds a blockquote with the photo, the linked name, and the Attic description unchanged

#### Scenario: English reply
- **WHEN** a guest asks "Do you have a LoRa board?"
- **THEN** the blockquote holds an English translation of the full Attic description

#### Scenario: Item without a photo
- **WHEN** an item in the answer has no `main_attachment_url`
- **THEN** its blockquote has no image

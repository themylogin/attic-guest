# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

### Requirement: Locations are removed from tool results
When a tool result is JSON, the system SHALL remove every `location` and `location_id` key at any depth before it records the result and before the model receives it. Non-JSON results SHALL pass unchanged.

#### Scenario: Asset list with locations
- **WHEN** `list_assets` returns assets that carry `location` and `location_id`
- **THEN** the recorded tool result and the model input contain neither key
- **AND** every other field is unchanged

### Requirement: Model instructions define the guest assistant
Every model request SHALL carry instructions that tell the model to: answer only questions about items in the attic and refuse other requests in one sentence without tool calls; search in Russian; reply in the language of the user's latest message; never say where an item is stored; and link each item it mentions to `<ATTIC_URL>/assets/<id>` with its photo when it has one.

#### Scenario: Instructions sent
- **WHEN** a run calls the model
- **THEN** the request carries the instructions
- **AND** the instructions contain the item link pattern `<ATTIC_URL>/assets/<id>` with the configured `ATTIC_URL`

#### Scenario: Off-topic request
- **WHEN** a guest asks "Write me a short poem about the sea."
- **THEN** the answer is one sentence saying the assistant only helps find things in the attic
- **AND** the run makes no tool calls

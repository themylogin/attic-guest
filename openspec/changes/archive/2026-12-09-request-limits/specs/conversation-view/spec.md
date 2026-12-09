# Spec Delta

## MODIFIED Requirements

### Requirement: Page shows stored events in order
The page SHALL list every stored event of the conversation in creation order: user messages, assistant messages, tool calls, tool results, run failures, and limit notices.

#### Scenario: Reload after a finished run
- **WHEN** a visitor reloads a conversation whose run called one tool and then answered
- **THEN** the page shows the user message, the tool call, the tool result, and the assistant message in that order

#### Scenario: Limit notice rendered
- **WHEN** a visitor opens a conversation whose last message was refused by the request limit
- **THEN** the page shows the refused user message, then a warning box with the notice text
- **AND** the prompt box is enabled

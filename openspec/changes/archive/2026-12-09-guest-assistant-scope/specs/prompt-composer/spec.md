# Spec Delta

## ADDED Requirements

### Requirement: Message length is limited
A message SHALL hold at most 1,000 characters. The prompt box SHALL not accept more. The server SHALL reject a longer message with HTTP 400, create no conversation, and start no run.

#### Scenario: Typing past the limit
- **WHEN** a visitor types 1,200 characters into the prompt box
- **THEN** the prompt box holds the first 1,000

#### Scenario: Long message sent directly
- **WHEN** a client posts a 1,001-character message to `/conversations`
- **THEN** the response status is 400
- **AND** no conversation is created

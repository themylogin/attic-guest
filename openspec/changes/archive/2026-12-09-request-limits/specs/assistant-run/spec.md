# Spec Delta

## MODIFIED Requirements

### Requirement: Runs are traced to Langfuse
Each run SHALL create one Langfuse trace that contains the model calls and the tool calls. The trace SHALL carry the conversation id as session id and the visitor IP that started the run as user id. Langfuse settings come from `LANGFUSE_SECRET_KEY`, `LANGFUSE_PUBLIC_KEY`, and `LANGFUSE_BASE_URL`.

#### Scenario: Run traced
- **WHEN** a run finishes
- **THEN** Langfuse holds one trace with the conversation id as session id
- **AND** the trace contains one generation per model call and one span per tool call

#### Scenario: Trace names the visitor
- **WHEN** a visitor with IP `203.0.113.7` sends a message and the run finishes
- **THEN** the trace of that run carries user id `203.0.113.7`

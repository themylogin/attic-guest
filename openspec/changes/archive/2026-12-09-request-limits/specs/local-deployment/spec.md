# Spec Delta

## MODIFIED Requirements

### Requirement: Configuration comes from .env
The web service SHALL read `OPENAI_KEY`, `ATTIC_URL`, `ATTIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_BASE_URL`, and `TRUSTED_PROXY` from the environment that Compose loads from `.env`. A missing variable SHALL stop the service at startup with a message that names the variable.

#### Scenario: Missing variable
- **WHEN** `.env` lacks `ATTIC_KEY`
- **THEN** the web service exits at startup
- **AND** the log names `ATTIC_KEY`

#### Scenario: Test stacks name the proxy
- **WHEN** the unit test or end-to-end profile starts
- **THEN** its environment sets `TRUSTED_PROXY`
- **AND** the web service starts without a `.env` value for it

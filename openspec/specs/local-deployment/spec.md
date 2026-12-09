# local-deployment Specification

## Purpose

Runs the whole project with Docker Compose, reachable on one local port, with configuration from `.env` and conversations kept across restarts.

## Requirements

### Requirement: Compose stack starts with one command
`docker compose up` from the project root SHALL start the web service after the migration service completes. No other install step is needed on the host.

#### Scenario: Fresh start
- **WHEN** a user runs `docker compose up -d` in a clean checkout with a valid `.env`
- **THEN** the migration service exits with status 0
- **AND** the web service starts after it and serves `/`

### Requirement: Port is published only through the override file
`compose.yaml` SHALL publish no ports. `compose.override.yaml` SHALL publish the web service on `0.0.0.0` at one port.

#### Scenario: Default start publishes the local port
- **WHEN** a user runs `docker compose up -d`
- **THEN** `http://<host>:<port>/` answers on every host interface

#### Scenario: Start without the override
- **WHEN** a user runs `docker compose -f compose.yaml up -d`
- **THEN** no host port is published

### Requirement: Configuration comes from .env
The web service SHALL read `OPENAI_KEY`, `ATTIC_URL`, `ATTIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_PUBLIC_KEY`, and `LANGFUSE_BASE_URL` from the environment that Compose loads from `.env`. A missing variable SHALL stop the service at startup with a message that names the variable. `TRUSTED_PROXY` is optional.

#### Scenario: Missing variable
- **WHEN** `.env` lacks `ATTIC_KEY`
- **THEN** the web service exits at startup
- **AND** the log names `ATTIC_KEY`

#### Scenario: Unit tests name the proxy
- **WHEN** the unit test profile starts
- **THEN** its environment sets `TRUSTED_PROXY`, so tests can set the visitor IP with `X-Real-IP`

### Requirement: Conversations survive a restart
Conversations and events SHALL live in a SQLite database on a named Compose volume.

#### Scenario: Restart keeps data
- **WHEN** a user creates a conversation, then runs `docker compose down` and `docker compose up -d`
- **THEN** `/conversations/<id>` still shows the conversation

### Requirement: Schema changes run as migrations
Database schema changes SHALL run in the one-shot migration service before the web service starts. The web service SHALL not create or alter tables.

#### Scenario: Migration service runs first
- **WHEN** the stack starts
- **THEN** the web service waits for the migration service to complete successfully

### Requirement: Tests run in Docker
Unit tests and end-to-end tests SHALL run through Compose profiles. End-to-end tests SHALL drive a real browser against the running web service with fake OpenAI and fake MCP services.

#### Scenario: End-to-end run
- **WHEN** a user runs the end-to-end profile
- **THEN** a browser submits a prompt, follows the redirect, and sees a tool call and an assistant answer that the fakes scripted
- **AND** the run makes no request to the real OpenAI or Attic hosts

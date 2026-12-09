# request-limits Specification

## Purpose

Finds the IP address of each visitor and caps how many assistant runs one address may start per day.

## Requirements

### Requirement: Trusted proxy comes from the environment
The app SHALL read `TRUSTED_PROXY` from the environment when it is set. The value SHALL be one IP address or one CIDR network. An invalid value SHALL stop the service at startup. When the variable is absent, the app SHALL trust no proxy.

#### Scenario: Missing variable
- **WHEN** the environment lacks `TRUSTED_PROXY`
- **THEN** the service starts
- **AND** every request uses its peer address as the visitor IP, whatever `X-Real-IP` says

#### Scenario: Network value
- **WHEN** `TRUSTED_PROXY` is `172.18.0.0/16`
- **THEN** the service starts and treats every peer in that network as the proxy

### Requirement: Visitor IP comes from the proxy header
When the peer address of a request is inside `TRUSTED_PROXY`, the visitor IP SHALL be the value of the `X-Real-IP` header. In every other case, including a missing header, the visitor IP SHALL be the peer address.

#### Scenario: Request through the proxy
- **WHEN** a request arrives from the trusted proxy with `X-Real-IP: 203.0.113.7`
- **THEN** the visitor IP is `203.0.113.7`

#### Scenario: Header from an untrusted peer
- **WHEN** a request arrives from `198.51.100.9`, which is not the trusted proxy, with `X-Real-IP: 203.0.113.7`
- **THEN** the visitor IP is `198.51.100.9`

#### Scenario: Proxy without the header
- **WHEN** a request arrives from the trusted proxy without `X-Real-IP`
- **THEN** the visitor IP is the proxy address

### Requirement: 100 runs per IP per 24 hours
One visitor IP SHALL start at most 100 assistant runs in any rolling 24-hour window. A run starts when a visitor sends a message that creates a conversation or adds a follow-up. Page views and event streams SHALL not count. A refused message SHALL not count.

#### Scenario: Within the limit
- **WHEN** an IP has started 99 runs in the last 24 hours and sends a message
- **THEN** a run starts and the count becomes 100

#### Scenario: Limit reached
- **WHEN** an IP has started 100 runs in the last 24 hours and sends a message
- **THEN** no run starts
- **AND** the count stays 100

#### Scenario: Window slides
- **WHEN** an IP started 100 runs, the oldest 24 hours and 1 second ago, and sends a message
- **THEN** a run starts

#### Scenario: Other IP is not affected
- **WHEN** one IP has reached the limit and another IP sends a message
- **THEN** a run starts for the other IP

### Requirement: Refused message gets a notice instead of an answer
When the limit is reached, the app SHALL still store the visitor's message in the conversation and redirect to the conversation page. In place of an assistant answer, the conversation SHALL hold a notice: "Too many requests from your address. Please try again in <wait>." The wait SHALL be the time until the oldest counted request leaves the window, rounded up to whole minutes, written as "N hours M minutes", "N hours", or "M minutes". The conversation SHALL accept a new message afterwards.

#### Scenario: New conversation over the limit
- **WHEN** an IP over the limit submits "Есть дрель?" on the main screen, and its oldest counted request is 23 hours 5 minutes 30 seconds old
- **THEN** the browser lands on `/conversations/<id>`
- **AND** the page shows the user message "Есть дрель?"
- **AND** the page shows the notice "Too many requests from your address. Please try again in 54 minutes."
- **AND** no model request is made

#### Scenario: Follow-up over the limit
- **WHEN** an IP over the limit sends a follow-up in an idle conversation, and its oldest counted request is 1 hour 30 minutes old
- **THEN** the conversation shows the follow-up and the notice "Too many requests from your address. Please try again in 22 hours 30 minutes."
- **AND** the conversation is idle and accepts another message

#### Scenario: Whole hours
- **WHEN** the oldest counted request is exactly 1 hour old
- **THEN** the notice ends with "try again in 23 hours."

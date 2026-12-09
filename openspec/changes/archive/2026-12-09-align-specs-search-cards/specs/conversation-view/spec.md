# Spec Delta

## ADDED Requirements

### Requirement: Blockquotes render as item cards
A blockquote in an assistant message SHALL render as a card: a colored left border, a tinted background, and rounded corners. Its text SHALL not be italic and SHALL have no added quotation marks. Images inside a card SHALL be at most 192 px tall.

#### Scenario: Card with a photo
- **WHEN** the assistant answers with a blockquote that holds a 600 × 900 px photo, a linked name, and a description
- **THEN** the card shows the photo at most 192 px tall
- **AND** the description text is upright, with no quotation marks before or after it

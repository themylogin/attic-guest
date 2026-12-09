# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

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

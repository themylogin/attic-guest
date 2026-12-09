# Proposal

## Why

Two instruction changes and a card style shipped without spec updates. The main specs still say the model searches in Russian only and links items with a photo. The app now searches Russian and Latin terms and presents each item as a citation card. This change brings the specs in line and adds the missing tests.

## What Changes

- Searches use both the Russian word and the original Latin term, because Attic names keep technical terms, brands, and model numbers in Latin letters ("LoRa", "Bluetooth", "Wi-Fi", "ESP32"). 214 of 395 names contain Latin words.
- Each item in an answer is a Markdown blockquote with the photo, the name linked to its Attic page, and the Attic description. Russian replies copy the description word for word. Replies in other languages translate the full description.
- Blockquotes in answers render as cards: colored left border, tinted background, rounded corners, no italics, no quotation marks, and photos at most 192 px tall.
- Already in the code: `attic_guest/instructions.md`, and the classes on `_event.html` and `conversation.html`. New: a fake answer with a card, plus unit and e2e tests.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `assistant-run`: the instructions requirement, plus new requirements for bilingual search and item cards.
- `conversation-view`: a new requirement for how item cards render.

## Impact

- No production code changes beyond what already runs.
- `tests/fakes/app.py`: new `CARD` prompt word.
- `tests/unit/test_runs.py`: assertions on the instruction text.
- `tests/e2e/test_chat.py`: card rendering test.

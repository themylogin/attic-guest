# Proposal

## Why

The chat serves guests who want to know whether an item is in the attic, so they can ask the owner to bring it. Today the model sees every Attic tool and every location, searches in the guest's language although the inventory is in Russian, and answers any question, including ones unrelated to the attic.

## What Changes

- The model gets only six Attic tools: `list_assets`, `search_assets`, `get_asset`, `list_categories`, `get_category`, `get_category_asset_counts`.
- The app removes `location` and `location_id` from every tool result. The model and the tool rows never see a location.
- The run sends fixed instructions to the model:
  - It answers only questions about items in the attic. Other requests get a one-sentence refusal with no tool calls.
  - It always searches in Russian, with word stems and synonyms.
  - It replies in the language of the user's latest message.
  - It never says where an item is stored.
  - It links every item it mentions to its Attic page and shows the item's photo when there is one.
- Assistant answers show Markdown images.
- A message is limited to 1,000 characters. A run is limited to 8 tool rounds, down from 20.

A live probe on the real inventory checked the instructions. It used English, Russian, and Spanish questions, an item with a photo, a category question, and an off-topic request.

Attic item pages need an Attic login, so the links help the owner, for example when a guest forwards a conversation. Photo URLs open without a login, so guests see the photos.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `assistant-run`: the tool allowlist, the location filter, the model instructions, and the round limit of 8.
- `conversation-view`: assistant answers render Markdown images.
- `prompt-composer`: a message is limited to 1,000 characters.

## Impact

- `attic_guest/runs.py`: tool filter, location filter, instructions, round limit.
- New `attic_guest/instructions.md` with the model instructions; `attic_guest/app.py` reads it.
- `attic_guest/web.py` and the composer templates: length limit.
- `tests/fakes/app.py`: fake tools follow the allowlist and return location fields. New `IMAGE` prompt word and a fake photo file.
- Unit and e2e tests for the new behavior.

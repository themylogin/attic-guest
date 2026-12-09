# Tasks

## 1. Run behavior

- [x] 1.1 Update the fakes (D6): `search_assets` returns `location` and `location_id`, `get_asset` raises `ToolError` for an unknown id, add `delete_asset`, switch the `BROKEN` script to `get_asset`; verify the fakes service starts and lists the three tools.
- [x] 1.2 Filter the tool list to the six names (D2); verify a unit test shows the model request holds `search_assets` and `get_asset` but not `delete_asset`.
- [x] 1.3 Remove `location` and `location_id` from JSON tool results (D3); verify a unit test shows neither key in the stored `tool_result` nor in the next model input, and a non-JSON error text passes unchanged.
- [x] 1.4 Lower the round limit to 8 (D4); verify the `LOOP` unit test counts 8 tool calls and the failure text "stopped after 8 tool rounds without a final answer".
- [x] 1.5 Add `attic_guest/instructions.md`, read it in `create_app`, and send it on every Responses call (D1); verify a unit test shows both calls of a tool round carry instructions that contain "http://fakes:8000/assets/<id>".

## 2. Web

- [x] 2.1 Add `MAX_MESSAGE_LENGTH`, the 400 response in both POST routes, and `maxlength` in both composers (D4); verify unit tests for a 1,001-character post to `/conversations` and to `/conversations/{id}/messages`, and that 1,000 characters still pass.
- [x] 2.2 Add the image classes to assistant messages (D5) and the `IMAGE` fake script with a served PNG; verify a unit test renders `<img src="https://attic.example/files/drill.jpg" alt="Red drill">`.

## 3. End-to-end tests

- [x] 3.1 Update e2e tests broken by the fake changes; verify the full suite passes.
- [x] 3.2 Add e2e tests: typing 1,200 characters leaves 1,000 in the prompt box, and an `IMAGE` answer shows a loaded image no taller than 320 px; verify both pass.

## 4. Integration check

- [x] 4.1 Run the `test`, `check`, and e2e suites from a clean build; verify all green.
- [x] 4.2 Rebuild the real stack and ask through the app, in English, Russian, and Spanish, plus one off-topic request; verify answers come in the question's language, searches use Russian, item links and photos appear, no location appears, and the off-topic request gets a one-sentence refusal with no tool rows.
- [x] 4.3 Update `README.md` with the tool allowlist, the location filter, the limits, and where the instructions live; verify the README matches the code.

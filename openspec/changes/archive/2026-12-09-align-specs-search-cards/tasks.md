# Tasks

## 1. Tests for the shipped behavior

- [x] 1.1 Extend `test_every_model_call_carries_the_instructions` to pin the bilingual search sentence ("both "блютуз" and "Bluetooth", both "лора" and "LoRa"") and the description rule ("copy the description from Attic word for word"); verify the unit test passes.
- [x] 1.2 Add the fake prompt word `CARD`: the answer is one blockquote with `![Red drill](http://fakes:8000/files/drill.png)`, a bold linked name, and a description line; verify a unit test sees the scripted answer through the runner.
- [x] 1.3 Add an e2e test with `CARD`: the card image is at most 192 px tall, the description is not italic, and the `::before` and `::after` content of the card paragraphs is `none`; verify it passes.

## 2. Integration check

- [x] 2.1 Run the `test`, `check`, and e2e suites; verify all green.
- [x] 2.2 Ask the real app "Есть лора?" and "Do you have a LoRa board?"; verify both searches use "лора" and "LoRa", the Russian card copies the Attic description word for word, and the English card holds a full translation.

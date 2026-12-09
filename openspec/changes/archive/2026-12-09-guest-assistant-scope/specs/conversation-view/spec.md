# Spec Delta

## MODIFIED Requirements

### Requirement: Assistant answers render as Markdown
Assistant messages SHALL render Markdown: paragraphs, emphasis, lists, code, tables, links, and images. Images SHALL fit the message width and have a height limit. Raw HTML in the answer SHALL show as text. Links and images with schemes other than http, https, and mailto SHALL not render.

#### Scenario: List in an answer
- **WHEN** the assistant answers "Found:\n\n- **Red drill**\n- Blue drill"
- **THEN** the page shows a list of two items with "Red drill" in bold

#### Scenario: HTML in an answer
- **WHEN** the assistant answers "<script>alert(1)</script>"
- **THEN** the page shows that text literally and runs no script

#### Scenario: Photo in an answer
- **WHEN** the assistant answers "![Red drill](https://attic.example/files/drill.jpg)"
- **THEN** the page shows the image with alt text "Red drill"
- **AND** the image is no wider than the message and no taller than the height limit

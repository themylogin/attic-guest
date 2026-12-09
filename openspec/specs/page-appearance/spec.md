# page-appearance Specification

## Purpose

Defines the look shared by all pages: colors that follow the system setting, a layout that works on phones, and styles served by the app itself.

## Requirements

### Requirement: Colors follow the system setting
Pages SHALL use a light theme when the browser prefers a light color scheme and a dark theme when it prefers dark.

#### Scenario: Dark system setting
- **WHEN** a browser with a dark color-scheme preference opens any page
- **THEN** the page background is dark and the text is light

### Requirement: Pages work on narrow screens
Every page SHALL fit a 375 px wide viewport without horizontal scrolling. Tool output and long words SHALL wrap or scroll inside their own box.

#### Scenario: Phone width
- **WHEN** a conversation with a long tool result opens in a 375 px wide viewport
- **THEN** the page has no horizontal scroll
- **AND** the prompt box stays visible at the bottom

### Requirement: Styles are served by the app
Pages SHALL load all CSS and JavaScript from the app itself. Pages SHALL work without access to any other host.

#### Scenario: No outside hosts
- **WHEN** a page loads in a browser that can reach only the app
- **THEN** every stylesheet and script request succeeds

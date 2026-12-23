# Architecture

This document explains how requests move through the application and what each
layer is responsible for.

## Overview

The app is a FastAPI wrapper around MISP with two entry points:

- a REST API under routes such as `/events`, `/feeds`, and `/health`
- a small server-rendered UI under `/`, `/ui/events`, and `/ui/feeds`

The core flow is:

```text
Client or browser
    ->
Router
    ->
Service
    ->
MISP client wrapper
    ->
MISP
```

## Application Startup

[main.py](main.py) creates the FastAPI application, registers all routers,
and mounts the static directory.

It wires together:

- UI routers from `routers/ui/`
- API routers from `routers/api/`
- static files from `static/`

## Layer Responsibilities

### Routers

Routers define the HTTP endpoints and keep request handling thin.

- `routers/api/` exposes machine-facing REST endpoints
- `routers/ui/` exposes browser-facing endpoints that render templates

Routers should delegate business logic to services instead of calling MISP
directly.

### Services

Services contain the main application logic.

Examples:

- `services/event_service.py` handles event actions such as create, publish,
  unpublish, delete, and filtering
- `services/feed_service.py` handles feed actions
- `services/export_service.py` formats exports as downloadable responses
- `services/import_service.py` contains JSON, STIX, and custom STIX import flows

This layer is where validation, orchestration, and response shaping happen.

### Client Layer

[clients/misp_client.py](clients/misp_client.py) owns direct communication
with MISP through PyMISP.

It:

- loads `MISP_URL`, `MISP_API_KEY`, and `MISP_SSL_VERIFY`
- creates a shared `ExpandedPyMISP` client
- exposes wrapper functions such as `create_event`, `get_event`,
  `publish_event`, `list_feeds`, and `search_attributes`

This keeps MISP-specific calls out of routers.

### Helpers

Helpers support the service layer with reusable utilities.

- `helpers/validation.py` validates uploads, IPs, and domains
- `helpers/pattern_extractors.py` extracts values from STIX patterns
- `helpers/misp_utils.py` normalizes MISP responses and maps STIX indicators
- `helpers/datetime_utils.py` normalizes timestamps

### Models and Schemas

[models.py](models.py) contains the Pydantic request models.

`schemas/` currently re-exports those models for router imports.

### Templates

`templates/` contains the HTML used by the UI routes.

The UI is server-rendered and uses HTMX to fetch partial updates for feeds,
events, notices, and modal content.

## API Flow

A typical API request goes through these steps:

1. a request hits a route in `routers/api/`
2. the router validates the basic request shape with FastAPI/Pydantic
3. the router calls a service function
4. the service calls the MISP client wrapper
5. the MISP client performs the PyMISP request
6. the service shapes the result and returns it

Example:

```text
POST /events/import-custom-stix
    ->
routers/api/imports.py
    ->
services/import_service.import_custom_stix_payload(...)
    ->
clients/misp_client.py
    ->
MISP
```

## UI Flow

The UI follows the same service layer but returns rendered HTML instead of raw
JSON.

1. the browser opens `/`
2. `routers/ui/home.py` renders `templates/index.html`
3. HTMX requests partials such as `/ui/feeds` and `/ui/events`
4. UI routers call the same services used by the API layer
5. the server returns HTML partials such as `feeds_table.html` and
   `events_table.html`

This keeps UI behavior and API behavior aligned because they share the same
service functions.

## Custom STIX Import Flow

The most involved path is `POST /events/import-custom-stix`.

The flow is:

1. the API route receives a JSON payload
2. `import_custom_stix_payload(...)` validates that the payload is an object
3. the service reads:
   - top-level indicator objects
   - optional `relationships`
   - optional `eventID`
4. if `eventID` exists, the service searches MISP for the attribute value
   `external_event_id=<eventID>`
5. if a matching event is found, the existing event is returned and no new event
   is created
6. otherwise, a new MISP event is created
7. indicator patterns are converted into MISP attributes
8. relationship details are also converted into attributes and tags
9. duplicate type/value pairs are skipped within the target event
10. the event is optionally published
11. the response returns a summary of what was added, skipped, and published

## Idempotency

The custom STIX import flow is idempotent only when the payload contains
`eventID`.

That external ID is stored as a MISP text attribute:

```text
external_event_id=<eventID>
```

On repeated imports, the service searches for that exact value and returns the
existing event instead of creating a duplicate.

If `eventID` is missing, the app cannot reliably identify the payload as the
same source event, so a new MISP event may still be created.

## Error Handling

Most router code stays minimal. Services translate MISP errors into
`HTTPException` responses so the API and UI both get consistent error behavior.

This is why the service layer is the main place to look when debugging workflow
logic.

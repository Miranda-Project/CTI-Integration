# MISP API Interface

This project provides a simple web interface and API wrapper for interacting with
[MISP](https://www.misp-project.org/). It lets users query, create, import,
export, publish, and manage threat intelligence data from MISP through both a
REST API and a minimal UI.

## Features

- REST API endpoints for MISP events, feeds, imports, exports, and health checks.
- Lightweight Jinja/HTMX-style web UI for browsing events and feeds.
- JSON, STIX, and custom STIX-like import flows.
- Event export support for JSON, STIX, and STIX2.
- Dockerized setup for local or containerized deployment.
- Configurable MISP connection through environment variables.
- Optional background jobs for long-running event creation and import calls.
- Short-lived event read caching to reduce repeated MISP fetch latency.
- Modular Python structure with client, router, service, helper, and schema layers.

## Project Structure

```text
misp-api/
|-- clients/                 # PyMISP client wrapper and raw MISP operations
|   |-- misp_client.py
|   `-- __init__.py
|-- helpers/                 # Validation, datetime, STIX parsing, and MISP helpers
|   |-- datetime_utils.py
|   |-- misp_utils.py
|   |-- pattern_extractors.py
|   |-- validation.py
|   `-- __init__.py
|-- routers/
|   |-- api/                 # REST API routes
|   |   |-- events.py
|   |   |-- feeds.py
|   |   |-- health.py
|   |   |-- imports.py
|   |   `-- __init__.py
|   `-- ui/                  # UI routes and partial rendering
|       |-- events.py
|       |-- feeds.py
|       |-- home.py
|       `-- __init__.py
|-- services/                # Business logic around MISP operations
|   |-- event_service.py
|   |-- export_service.py
|   |-- feed_service.py
|   |-- import_service.py
|   `-- __init__.py
|-- static/                  # Static assets for the web UI
|   `-- styles.css
|-- templates/               # HTML templates for the web UI
|   |-- base.html
|   |-- event_detail.html
|   |-- events_table.html
|   |-- feeds_table.html
|   |-- index.html
|   `-- notice.html
|-- .dockerignore
|-- .env.sample              # Example environment configuration
|-- docker-compose.yml       # Docker Compose setup
|-- Dockerfile               # Docker image definition
|-- entrypoint.sh            # Entrypoint script for the container
|-- main.py                  # FastAPI application and router registration
|-- models.py                # Pydantic request models
|-- requirements.txt         # Python dependencies
`-- __init__.py
```

## Architecture

For request flow, module responsibilities, and the custom STIX import workflow,
see [docs/architecture.md](architecture.md).

## Configuration

Create an environment file from `.env.sample` and provide MISP connection values:

```env
MISP_URL=https://your-misp.example
MISP_API_KEY=your-api-key
MISP_SSL_VERIFY=false
MISP_API_CACHE_TTL_SECONDS=5
MISP_API_CACHE_MAX_ENTRIES=256
MISP_API_JOB_WORKERS=4
MISP_API_MAX_JOBS=512
```

## Performance Options

Long-running write/import endpoints support `async_mode=true`. When enabled, the
API queues the MISP operation and immediately returns a job ID:

```text
POST /events?async_mode=true
POST /events/upload-json?async_mode=true
POST /events/import/stix?async_mode=true
POST /events/import-custom-stix?async_mode=true
GET /jobs/{job_id}
```

Event list and event detail reads are cached briefly in memory. The cache is
cleared after event creation, deletion, publication changes, and imports.

## Deployment

Build and start the container:

```bash
docker-compose up -d
```

View logs:

```bash
docker-compose logs -f
```

Access the web interface:

```text
http://${HOST}:8080
```

## Requirements

- Access to a running MISP instance.
- A valid MISP API key.
- Docker and Docker Compose for containerized deployment.

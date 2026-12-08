# Market News Assistant

A reliable, evidence-grounded backend for ingesting,
analyzing, and querying company news from an unreliable
news feed.

Developed for the AI & Backend Product Engineer
internship engineering assignment.

## Project Overview

Market News Assistant transforms unstructured company
news into structured events, company-specific sentiment,
and conversational responses.

The application operates without external LLM APIs,
providing deterministic, low-cost and explainable results.

## Key Features

- Reliable paginated news ingestion.
- Retry handling for network and server failures.
- Invalid article detection and rejection.
- Article version and withdrawal handling.
- Idempotent ingestion.
- Fuzzy company name resolution.
- Ambiguous company clarification.
- Event extraction and duplicate consolidation.
- Correction-aware numerical extraction.
- Rumour and denial detection.
- Company-specific sentiment analysis.
- Evidence-backed responses.
- Persistent conversational memory.
- English and basic Hinglish support.
- Multi-company comparison.
- Confirmation-based deletion.
- Prompt injection detection.
- Investment advice refusal.

## Technology Stack

| Component | Technology |
|---|---|
| Language | Python 3.11 |
| Backend | FastAPI |
| ASGI Server | Uvicorn |
| Database | SQLite |
| HTTP Client | HTTPX |
| Entity Resolution | RapidFuzz |
| Validation | Pydantic |
| Testing | Pytest |
| Intelligence | Rule-based NLP |

## System Architecture

    Unreliable News Feed
            |
            v
    Feed Client and Retry Handling
            |
            v
    Validation and Version Management
            |
            v
    SQLite Database
            |
            v
    Company Entity Resolution
            |
            +-----------------------+
            |                       |
            v                       v
    Event Extraction       Sentiment Analysis
            |                       |
            +-----------+-----------+
                        |
                        v
                Chat Intelligence
                        |
                        v
                  FastAPI REST API

The application separates ingestion, entity resolution,
event extraction, sentiment analysis, security and
conversation management into independent modules.

## Project Structure

    market-news-assistant/
    |
    |-- app/
    |   |-- main.py
    |   |-- config.py
    |   |-- database.py
    |   |-- schemas.py
    |   |-- services/
    |   |   |-- feed_client.py
    |   |   |-- ingestion.py
    |   |   |-- entity_resolver.py
    |   |   |-- article_mapper.py
    |   |   |-- event_extractor.py
    |   |   |-- sentiment_analyzer.py
    |   |   |-- chat_service.py
    |   |-- utils/
    |       |-- security.py
    |
    |-- evaluation/
    |   |-- run_evaluation.py
    |   |-- run_article_evaluation.py
    |   |-- chat_evaluation_results.json
    |   |-- article_evaluation_results.json
    |   |-- test_results.xml
    |   |-- test_results.txt
    |   |-- EVALUATION.md
    |
    |-- tests/
    |   |-- test_api.py
    |
    |-- feed/
    |-- samples/
    |-- requirements.txt
    |-- API_CONTRACT.md
    |-- NOTES.md
    |-- README.md

## Installation

### Prerequisites

- Python 3.11 or compatible version
- Git
- pip

### Create a virtual environment

    python -m venv .venv

Windows PowerShell:

    .venv\Scripts\Activate.ps1

Linux or macOS:

    source .venv/bin/activate

### Install dependencies

    pip install -r requirements.txt

## Running the Application

### Terminal 1: Start the provided news feed

    python feed/server.py

Feed URL:

    http://localhost:9000

### Terminal 2: Start the backend

    python -m uvicorn app.main:app --port 8000

Backend URL:

    http://localhost:8000

Interactive API documentation:

    http://localhost:8000/docs

No external LLM API key is required.

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | /reset | Reset stored application data |
| POST | /ingest | Ingest company news |
| GET | /companies/{ticker}/timeline | Company events |
| GET | /companies/{ticker}/sentiment | Company sentiment |
| POST | /chat | Conversational news assistant |

See API_CONTRACT.md for the original API requirements.

## Example Requests

### Ingest news

POST /ingest

    {
        "feed_url": "http://localhost:9000"
    }

### Retrieve company timeline

GET /companies/KOVM/timeline

### Retrieve company sentiment

GET /companies/KOVM/sentiment

### Ask a question

POST /chat

    {
        "session_id": "demo-session",
        "message": "What happened to Kovrin Motors?"
    }

### Conversational follow-up

POST /chat

    {
        "session_id": "demo-session",
        "message": "Is the news positive or negative?"
    }

### Compare companies

    {
        "session_id": "demo-session",
        "message": "Compare Kovrin Motors and Zentara Foods"
    }

### Ambiguous company resolution

    {
        "session_id": "demo-session",
        "message": "What happened to Zentara?"
    }

The assistant requests clarification when multiple
companies match the same name.

### Safe deletion

    {
        "session_id": "demo-session",
        "message": "Delete Kovrin Motors data"
    }

The assistant requests explicit confirmation before
performing the deletion.

Replying "no" cancels the operation.

## Reliability

The ingestion pipeline is designed to handle:

- Rate limiting.
- Temporary server errors.
- Network timeouts.
- Malformed JSON.
- Invalid articles.
- Duplicate records.
- Article corrections and version updates.
- Withdrawn news.

Repeated ingestion was verified to preserve the tested
database contents.

## Security

Article text and user messages are treated as
untrusted input.

Implemented safeguards include:

- Rule-based prompt injection detection.
- Investment advice refusal.
- Parameterized database queries.
- Explicit deletion confirmation.
- Session-specific conversational memory.
- API request validation.
- Evidence-backed responses.

These safeguards reduce risk but are not a complete
security boundary against all possible hostile inputs.

## Evaluation Results

| Evaluation | Result |
|---|---|
| Automated integration tests | 17/17 passed |
| Original chat evaluation | 30/30 passed |
| Original article evaluation | 12/12 passed |
| Chat evaluation accuracy | 100% |
| Article evaluation accuracy | 100% |
| Average local chat latency | 103.58 ms |
| Average article classification latency | 0.868 ms |
| External LLM API cost per message | USD 0.00 |

### Evaluation Improvements

| Evaluation | Initial | Improved |
|---|---|---|
| Chat evaluation | 86.67% | 100% |
| Article evaluation | 83.33% | 100% |

The evaluation cases were used to refine the
implementation. These results are not independent
held-out or official hidden-test scores.

Infrastructure and computing costs are excluded.

## Running Tests

Start both the feed and backend, then populate the
database using POST /ingest before running integration
tests.

### Provided sample checker

    python samples/check.py

### Automated integration tests

    python -m pytest tests/test_api.py -v

### Chat evaluation

    python evaluation/run_evaluation.py

### Article evaluation

    python evaluation/run_article_evaluation.py

### Generate XML test report

    python -m pytest tests/test_api.py -v --junitxml=evaluation/test_results.xml

Detailed evaluation results and known failures are
documented in evaluation/EVALUATION.md.

## Design Decisions

- FastAPI for typed and lightweight REST APIs.
- SQLite for simple local persistence.
- Rule-based intelligence for deterministic execution.
- Fuzzy matching for company name variations.
- Modular services for maintainability.
- Evidence-based responses instead of unsupported
  generated claims.

Additional engineering trade-offs are documented
in NOTES.md.

## Known Limitations

- Rule-based NLP may struggle with complex language,
  sarcasm, negation and unfamiliar expressions.
- Sentiment patterns may produce false positives.
- Complex multi-company articles may require more
  advanced evidence attribution.
- Prompt injection detection is heuristic.
- Large datasets require indexing, caching and
  ingestion optimizations.
- Integration tests require a running backend.
- Hidden assignment test performance is unknown.

## LLM Execution Mode

The current implementation uses rule-based intelligence.

No Gemini or OpenAI API calls are made.

The rule-based mode is the implemented and evaluated
execution mode. It requires no external API key.

## Assignment Scope

The implementation addresses the core engineering
assignment using Python and the provided fictional
news feed.

The original feed server and API contract are retained.

The optional real-news API integration, Docker packaging
and user interface are not included.

## Future Improvements

- Optional LLM-assisted extraction.
- Stronger multilingual understanding.
- Independent held-out evaluation datasets.
- Improved semantic event deduplication.
- PostgreSQL support for larger datasets.
- Background ingestion workers.
- Structured observability and monitoring.
- Docker-based execution.

## Disclaimer

All companies and news in the provided feed are
fictional.

This application is intended for engineering evaluation
and does not provide investment advice.
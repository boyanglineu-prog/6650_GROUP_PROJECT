# Proposal: Conversation ID & PostgreSQL for SkiTrak Concierge

## 1. Overview

The Concierge requires two infrastructure capabilities:

- **Conversation ID:** Allow multiple Concierge Ask requests, including requests handled by different Worker instances, to share conversation history.
- **PostgreSQL with pgvector:** Persist conversation history and support resort-information retrieval.

## 2. Conversation ID

### Current implementation

- Java currently publishes Concierge Ask messages without a `conversationId`.
- Python Worker already supports the optional `conversationId` field.
- If no ID is provided, the Worker uses `skier-{skierID}` as a fallback.
- The Concierge uses this ID to load and save conversation history in PostgreSQL.
- History is isolated by `skier_id`.
- Only completed answers are saved; failed and degraded answers are not saved.

### Proposed design

Java Server generates a UUID for each new conversation.

- `jobId`: A unique UUID for each individual Concierge job.
- `conversationId`: A UUID shared by all Ask requests in the same conversation.

The workflow:

1. Client sends a new Concierge Ask request without a `conversationId`.
2. Java generates a UUID, returns it to the Client, and includes it in the RabbitMQ message.
3. Client stores the ID and includes it in subsequent Ask requests.
4. Java validates and reuses the supplied ID when publishing subsequent jobs.
5. Python Worker passes the ID to the Agent Orchestrator.
6. Agent Orchestrator loads the conversation history from PostgreSQL, processes the request, and saves the completed conversation.

Each conversation must belong to its owning `skier_id`. Java should validate client-supplied IDs to prevent one skier from accessing another skier's conversation.

The existing `skier-{skierID}` fallback will remain temporarily for backward compatibility. The Python Agent already supports `conversationId`, so no major Agent changes are expected.

## 3. PostgreSQL and pgvector

### Current situation

The shared database uses `postgres:16`, which does not include pgvector. The RAG setup requires this extension to create and use vector embeddings.

### Proposed change

Switch the PostgreSQL image to:

`pgvector/pgvector:pg16`

Keep the existing infrastructure unchanged:

- Container: `pg`
- Database: `ski`
- Volume: `pgdata`
- PostgreSQL version: 16
- Port: 5432

All data remains in the same database, separated by schemas:

| Schema | Data | Owner |
|---|---|---|
| `public` | Existing SkiTrak data and Java job records | Java / SkiTrak |
| `concierge` | Conversation history, resort documents, and vector embeddings | Python Concierge |

Enable the `vector` extension in database `ski`. No separate database or PostgreSQL server is needed.

## 4. Deployment

1. Back up the existing database.
2. Verify volume compatibility with the new image.
3. Switch to `pgvector/pgvector:pg16`.
4. Run `setup_history_db.sh`.
5. Run `setup_rag_db.sh`.
6. Ingest resort documents.
7. Ensure Java has initialized `concierge_job` before starting the Python Worker.

### Database configuration

- **Java:** `DB_URL`, `DB_USER`, `DB_PASSWORD`
- **Python Worker:** `AGENT_DB_DSN`
- **Setup and ingestion scripts:** `DB_URL`, `DB_USER`, `DB_PASSWORD`

All configurations must point to the same PostgreSQL database (`ski`).

## 5. Component Responsibilities

| Component | Responsibility |
|---|---|
| Client | Store and resend `conversationId` |
| Java Server | Generate, validate, return, and forward conversation IDs |
| Shared contract | Include the optional `conversationId` field in Concierge Ask messages and the API response |
| RabbitMQ Worker | Pass `conversationId` to the Concierge |
| Python Concierge | Manage conversation history and resort retrieval |
| Database owner | Manage the PostgreSQL image and deployment |

No Gateway changes are required. Java API, shared contract, and database infrastructure changes should be coordinated with their respective owners.
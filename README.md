# Echo Backend Architecture

Echo is a distributed real-time chat application built with FastAPI, PostgreSQL, and Redis. It is designed to demonstrate horizontal scalability, efficient database querying, and integrated AI features.

## Technical Implementation Overview

This project implements a multi-tenant chat architecture and a Retrieval-Augmented Generation (RAG) pipeline. Below is the technical breakdown of the backend systems implemented.

### 1. Data Isolation & Access Control (RBAC)
* **Authentication:** Stateless authentication using JWTs and Passlib (bcrypt) for password hashing. Password hashing is decoupled from WebSocket endpoints to prevent CPU bottlenecking during connection storms.
* **Multi-Tenancy:** Data is logically isolated using a Workspaces model. Users cannot access data from Workspaces they do not belong to.
* **Granular Permissions:** Channels and Direct Messages implement strict membership tables. API routes use dependency injection to verify membership before returning any data.

### 2. High-Performance Querying & Pagination
* **Cursor-Based Pagination:** Replaces standard `OFFSET/LIMIT` pagination to prevent full table scans when fetching chat history.
* **Composite B-Tree Indexes:** A composite index on `(channel_id, created_at DESC)` ensures that fetching the 50 most recent messages for any channel or DM requires an execution time of < 0.1ms on a 100k+ row dataset.

### 3. Real-Time Distributed WebSockets
* **Stateless Nodes:** The FastAPI servers do not hold global state. WebSocket connections are managed locally in memory on the node the user connects to.
* **Redis Pub/Sub Backplane:** When a message is sent to an API endpoint, it is persisted to PostgreSQL and the payload is published to a Redis channel. A background listener on every node receives this broadcast and routes the message to the appropriate local WebSockets.
* **Connection Pool Optimization:** Database sessions (`AsyncSessionLocal`) are explicitly closed after verifying a WebSocket connection, ensuring long-living WebSockets do not cause database connection pool starvation under concurrent load.

### 4. Background Processing (Celery)
* **Asynchronous Task Queues:** Heavy workloads (such as generating LLM thread summaries, parsing files, or sending offline emails) are pushed to Celery workers backed by Redis. This keeps the main FastAPI event loops unblocked for real-time traffic.

### 5. Workspace AI & RAG Pipeline
* **Privacy-Aware Search:** AI features strictly enforce PostgreSQL channel permissions. The AI can only retrieve messages, thread summaries, and documents that the requesting user is legally allowed to see.
* **Full-Text Search:** Implements PostgreSQL `TSVECTOR` and GIN Indexes to perform rapid keyword and semantic searches across historical messages.
* **OpenAI Tool Calling:** The "Workspace AI" acts as an agent, using function calling to decide when to query the database for past context or pending action items before returning a response to the user.

## Performance Benchmarks

The system was benchmarked using a 100,000+ row dataset and 4 load-balanced FastAPI nodes.

| Metric | Result |
| :--- | :--- |
| **Concurrent Users** | 100 Distinct Connections |
| **End-to-End Latency (Avg)** | 45.38 ms |
| **End-to-End Latency (P95)** | 61.64 ms |
| **DB Cursor Fetch Time** | < 0.05 ms |

## Local Setup & Execution

### Prerequisites
* Python 3.10+
* PostgreSQL running locally (default port 5433)
* Redis running locally (default port 6381)

### Installation
```bash
git clone https://github.com/yourusername/Echo.git
cd Echo
pip install -r requirements.txt
```

### Database Migrations
```bash
alembic upgrade head
```

### Running the Distributed Cluster
To simulate a multi-node deployment locally, run the provided batch script. This launches 4 independent Uvicorn instances on ports 8000, 8001, 8002, and 8003.

```powershell
.\start_distributed.bat
```
*(To run background AI tasks, execute `celery -A app.workers.celery_worker.celery_app worker --loglevel=info --pool=solo` in a separate terminal).*

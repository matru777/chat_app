# Echo Backend Architecture

Echo is a distributed real-time chat application built with FastAPI, PostgreSQL, and Redis. It is designed to demonstrate horizontal scalability, efficient database querying, and integrated AI features. The backend is structured to solve common scaling bottlenecks in real-time communication systems.

---

## 1. System Architecture Overview

The system operates across several decoupled layers to ensure high availability and responsiveness:

```mermaid
graph TD
    %% Clients
    C1[Client A] -->|HTTPS / WSS| LB[Load Balancer / Proxy]
    C2[Client B] -->|HTTPS / WSS| LB
    
    %% FastAPI Nodes (Auto-Scaling)
    subgraph FastAPI Cluster
        N1[Node 1]
        N2[Node 2]
        N3[...]
        N4[Node N]
    end
    
    LB --> N1
    LB --> N2
    LB --> N3
    LB --> N4

    %% Redis Backplane
    N1 <-->|Pub/Sub & Cache| R[(Redis)]
    N2 <-->|Pub/Sub & Cache| R
    N3 <-->|Pub/Sub & Cache| R
    N4 <-->|Pub/Sub & Cache| R

    %% PostgreSQL Database
    N1 -->|AsyncPG| DB[(PostgreSQL with GIN Indexes)]
    N2 -->|AsyncPG| DB
    N3 -->|AsyncPG| DB
    N4 -->|AsyncPG| DB

    %% Background Workers & AI
    subgraph AI Pipeline
        R -->|Task Queue| CW[Celery Workers]
        CW -->|Semantic Search| DB
        CW <-->|Function Calling / RAG| OAI((OpenAI API))
    end
```

* **API & WebSocket Layer:** Stateless FastAPI nodes handle incoming HTTP REST requests and maintain persistent WebSocket connections in memory.
* **Storage Layer:** A PostgreSQL database serves as the single source of truth for users, channels, workspaces, and chat history.
* **Messaging Backplane:** A Redis server provides a Pub/Sub mechanism to broadcast events across the isolated FastAPI nodes.
* **Asynchronous Workers:** Celery workers (backed by Redis) handle long-running, CPU-intensive, or network-bound tasks out of band.

---

## 2. Core Messaging & Real-Time Pipeline

The foundational chat features are engineered to handle high concurrency and strict data isolation.

### Authentication & Security
* **Stateless JWTs:** User authentication is handled via stateless JSON Web Tokens.
* **Decoupled Hashing:** Password hashing (using bcrypt via Passlib) is intentionally separated from the WebSocket connection flow. This prevents CPU bottlenecks and thread starvation when a large number of users attempt to connect simultaneously.

### Multi-Tenancy & Access Control
* **Workspace Isolation:** All data is strictly segregated by Workspaces. Users cannot query channels or messages outside their authenticated Workspace.
* **Role-Based Access Control (RBAC):** Access to specific public channels, private channels, and Direct Messages is governed by explicit membership junction tables in PostgreSQL. API endpoints utilize FastAPI dependency injection to verify these constraints before executing queries.

### Distributed WebSocket Pipeline
* **Stateless Nodes:** FastAPI instances do not hold global application state. WebSocket connections are managed locally within the memory of the node the user connects to.
* **Redis Pub/Sub Routing:** When a user sends a message via a standard HTTP POST request, the node persists the message to PostgreSQL and immediately publishes the payload to a `chat_updates` Redis channel. A background asyncio listener on every node consumes this channel and broadcasts the message to the appropriate local WebSockets. This allows the system to scale horizontally by simply adding more FastAPI nodes.
* **Connection Pool Resiliency:** A common failure point in WebSocket applications is holding a database connection open for the lifetime of the socket, leading to connection pool exhaustion. Echo prevents this by acquiring an `AsyncSession` only during the initial handshake to verify permissions, explicitly closing it, and keeping the WebSocket alive in memory without a persistent database lock.

### Database Design & Query Optimization
* **Cursor-Based Pagination:** Standard `OFFSET/LIMIT` pagination degrades significantly on large tables. Echo implements cursor-based pagination using the `created_at` timestamp to ensure constant-time data retrieval as chat history grows.
* **Composite B-Tree Indexing:** A composite index on `(channel_id, created_at DESC)` ensures that database scans for historical messages are restricted to the exact subset required. This optimization reduces query execution time to under 0.1ms, even on tables exceeding 100,000 rows.
* **Data Integrity:** Strict PostgreSQL `CHECK` constraints ensure that a message belongs to either a channel or a direct conversation, but never both or neither.

---

## 3. Asynchronous Tasks & AI Pipeline

To prevent real-time messaging from being delayed by heavy operations, the backend utilizes Celery for background processing and implements a sophisticated Retrieval-Augmented Generation (RAG) pipeline.

### Background Task Processing
* **Celery Integration:** Tasks that do not require an immediate HTTP response (e.g., sending offline email notifications, generating thread summaries, and indexing documents) are offloaded to a Celery queue.
* **Worker Independence:** Celery workers process these tasks asynchronously, ensuring the main FastAPI event loops remain entirely dedicated to I/O and WebSocket broadcasting.

### Privacy-Aware Retrieval-Augmented Generation (RAG)
* **Workspace AI Agent:** The application includes a dedicated AI assistant powered by OpenAI function calling. The AI acts as an intelligent agent capable of querying historical workspace data to answer questions.
* **Strict Permission Enforcement:** Before the AI executes a search query against the database, the backend calculates the exact set of channels and direct messages the requesting user is legally allowed to access. These `allowed_channel_ids` are injected as forced constraints into the SQL query, guaranteeing that the AI cannot leak private data.
* **Full-Text Semantic Search:** The backend implements PostgreSQL `TSVECTOR` data types and GIN (Generalized Inverted Index) indexes. This allows the AI to perform rapid, full-text semantic searches across massive amounts of historical chat data, thread summaries, and documents to construct its context window.
* **Action Item Extraction:** The AI pipeline can automatically parse conversational threads to extract pending tasks and action items, storing them in the database for users to query later.

---

## 4. Performance Benchmarks

The system was load-tested using a 100,000+ row dataset across a 4-node distributed local cluster to measure the efficiency of the architecture.

| Metric | Result | Description |
| :--- | :--- | :--- |
| **Concurrent Users** | 100 Connections | Distinct users connected simultaneously across 4 independent server nodes. |
| **End-to-End Latency (Avg)** | 45.38 ms | Time elapsed from HTTP POST to WebSocket delivery on a different node. |
| **End-to-End Latency (P95)** | 61.64 ms | 95% of all distributed messages were delivered in under 61.64 milliseconds. |
| **DB Cursor Fetch Time** | < 0.05 ms | Time to fetch 50 historical messages utilizing the composite B-Tree index. |

---

## 5. Local Setup & Execution

### Prerequisites
* Python 3.10+
* PostgreSQL (Running locally)
* Redis (Running locally)

### Installation
```bash
git clone https://github.com/yourusername/Echo.git
cd Echo
pip install -r requirements.txt
```

### Database Migrations
Initialize the database schema:
```bash
alembic upgrade head
```

### Running the Distributed Cluster
To simulate a multi-node production environment locally, execute the provided batch script. This launches 4 independent Uvicorn instances on ports 8000, 8001, 8002, and 8003.

```powershell
.\start_distributed.bat
```

To enable the AI pipeline and offline processing, start the Celery worker in a separate terminal:
```powershell
celery -A app.workers.celery_worker.celery_app worker --loglevel=info --pool=solo
```

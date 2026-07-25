# Echo 💬

> A high-performance, distributed real-time chat architecture built with FastAPI, PostgreSQL, and Redis Pub/Sub.

Echo is an enterprise-grade chat application designed to demonstrate horizontal scalability and extreme low-latency message delivery. By utilizing a stateless backend cluster connected via a Redis Pub/Sub backplane, Echo can handle thousands of concurrent WebSocket connections across multiple server nodes while maintaining sub-50ms message delivery times.

## 🚀 Key Features

* **Real-Time Distributed WebSockets:** Messages are instantly synced across isolated server nodes using a Redis Pub/Sub architecture.
* **Cursor-Based Pagination:** Highly optimized chat history retrieval for infinite scrolling without performance degradation.
* **Workspace & Channel Segregation:** Slack-like data models supporting Workspaces, Public Channels, and Direct Messages.
* **Asynchronous Background Processing:** Heavy tasks (like offline email notifications and AI thread summaries) are offloaded to Celery workers.
* **JWT Authentication & Security:** Secure, stateless user authentication with bcrypt password hashing decoupled from WebSocket connections to prevent CPU bottlenecks.

## 📊 Performance Benchmarks

Echo was rigorously stress-tested on a 4-node local cluster using a 100,000+ row dataset:

* **End-to-End Message Delivery Latency:** Achieved an average latency of **45.38 ms** (P95: **61.64 ms**) for 100 concurrent distinct users rapidly broadcasting messages.
* **Database Query Optimization:** Implemented composite B-Tree indexes on `(channel_id, created_at DESC)`, accelerating 100k+ row pagination queries from ~1.14 ms down to **< 0.05 ms** execution time.
* **Connection Pool Resiliency:** Decoupled SQLAlchemy async database sessions from persistent WebSocket lifecycles to prevent connection pool starvation under heavy concurrent load.

## 🏗️ System Architecture

1. **Clients:** Users connect via WebSockets to one of several available FastAPI nodes.
2. **FastAPI Nodes:** Independent, stateless server instances handling HTTP requests and WebSocket connections.
3. **PostgreSQL:** The central source of truth for Users, Messages, and Channels.
4. **Redis:** Acts as the high-speed Pub/Sub messaging backplane, routing messages instantly to the correct server node where the recipient's WebSocket is connected.
5. **Celery:** Consumes background queues for heavy lifting (emails, AI processing).

## 💻 Getting Started

### Prerequisites
* Python 3.10+
* PostgreSQL
* Redis

### Installation & Execution
1. Clone the repository:
   ```bash
   git clone https://github.com/yourusername/Echo.git
   cd Echo
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Set up your `.env` file with your PostgreSQL and Redis credentials.
4. Run the database migrations:
   ```bash
   alembic upgrade head
   ```
5. **Start the Distributed Cluster:**
   Echo comes with a script to simulate a distributed architecture by launching 4 independent server nodes on ports 8000, 8001, 8002, and 8003:
   ```powershell
   .\start_distributed.bat
   ```

Open multiple browser windows, navigate to the different ports, and watch the messages sync flawlessly in real time!

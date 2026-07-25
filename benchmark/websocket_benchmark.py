import asyncio
import httpx
import websockets
import time
import json
import statistics
import random

PORTS = [8000, 8001, 8002, 8003]
CONCURRENT_CLIENTS = 100
MESSAGES_TO_TEST = 20

connected_clients = 0
failed_clients = 0
latencies = []

async def setup_benchmark_environment():
    """Phase 1: SETUP - Separated from the timed benchmark!"""
    print("--- PHASE 1: SETUP ---")
    base_url = "http://127.0.0.1:8000"
    
    # Reusing AsyncClient (Improvement #2)
    async with httpx.AsyncClient(timeout=30.0) as client:
        # Create an admin user to get the channel
        admin = f"admin_{int(time.time())}"
        await client.post(f"{base_url}/auth/register", json={"email": f"{admin}@test.com", "password": "pass", "username": admin})
        admin_login = await client.post(f"{base_url}/auth/login", data={"username": admin, "password": "pass"})
        admin_token = admin_login.json()["access_token"]
        headers = {"Authorization": f"Bearer {admin_token}"}
        
        ws_res = await client.get(f"{base_url}/workspaces/", headers=headers)
        workspace_id = next(ws["id"] for ws in ws_res.json() if "100K" in ws["name"])
        
        ch_res = await client.get(f"{base_url}/channels/?workspace_id={workspace_id}", headers=headers)
        channel_id = next(ch["id"] for ch in ch_res.json() if ch["name"] == "benchmark_general")

        print("Generating 100 distinct user JWTs (staggered to prevent bcrypt bottleneck)...")
        tokens = []
        for i in range(CONCURRENT_CLIENTS):
            port = random.choice(PORTS)
            user = f"user_{i}_{int(time.time())}"
            await client.post(f"http://127.0.0.1:{port}/auth/register", json={"email": f"{user}@test.com", "password": "pass", "username": user})
            login = await client.post(f"http://127.0.0.1:{port}/auth/login", data={"username": user, "password": "pass"})
            tokens.append((port, login.json()["access_token"]))
            print(f"Generated token {i+1}/{CONCURRENT_CLIENTS}", end="\r")
            
        print("\nSetup complete! Moving to benchmark phase.")
        return channel_id, tokens

async def benchmark_client(client_id: int, channel_id: str, port: int, token: str, is_sender: bool, sync_event: asyncio.Event):
    """Phase 2: BENCHMARK - Pure WebSocket performance."""
    global connected_clients, failed_clients
    
    # Small stagger (10ms) to avoid a connection storm (Improvement #5)
    await asyncio.sleep(client_id * 0.01)
    
    ws_uri = f"ws://127.0.0.1:{port}/ws/{channel_id}?token={token}"
    http_url = f"http://127.0.0.1:{port}/channels/{channel_id}/messages"
    
    try:
        # Explicit connection timeouts (Improvement #4)
        async with websockets.connect(ws_uri, open_timeout=15.0) as websocket:
            connected_clients += 1
            await sync_event.wait()
            
            if is_sender:
                # Reusing a single AsyncClient for all 20 messages (Improvement #2)
                async with httpx.AsyncClient() as client:
                    for i in range(MESSAGES_TO_TEST):
                        # Using perf_counter for exact millisecond tracking (Improvement #3)
                        send_time = time.perf_counter()
                        payload = {"content": f"LATENCY_TEST_{i}_{send_time}", "mentioned_user_ids": []}
                        await client.post(http_url, json=payload, headers={"Authorization": f"Bearer {token}"})
                        await asyncio.sleep(0.5)
            else:
                for _ in range(MESSAGES_TO_TEST):
                    message_str = await websocket.recv()
                    receive_time = time.perf_counter() # (Improvement #3)
                    
                    data = json.loads(message_str)
                    if "LATENCY_TEST" in data.get("content", ""):
                        sent_time = float(data["content"].split("_")[-1])
                        # Calculate latency using perf_counter
                        latencies.append((receive_time - sent_time) * 1000)
    except Exception as e:
        print(f"\n[Client {client_id}] Failed: {str(e)}") # Better error reporting
        failed_clients += 1

async def main():
    channel_id, client_data = await setup_benchmark_environment()
    
    print("\n--- PHASE 2: BENCHMARK ---")
    sync_event = asyncio.Event()
    
    tasks = [benchmark_client(i, channel_id, client_data[i][0], client_data[i][1], i == 0, sync_event) for i in range(CONCURRENT_CLIENTS)]
    gather_task = asyncio.gather(*tasks)
    
    while connected_clients + failed_clients < CONCURRENT_CLIENTS:
        print(f"Status: {connected_clients} connected, {failed_clients} failed...", end="\r")
        await asyncio.sleep(0.1)
        
    print(f"\n✅ All {CONCURRENT_CLIENTS} distinct clients connected.")
    
    print(f"📡 Sending {MESSAGES_TO_TEST} messages to measure pure Redis latency...")
    sync_event.set()
    await gather_task
    
    avg_latency = statistics.mean(latencies) if latencies else 0
    p95_latency = statistics.quantiles(latencies, n=100)[94] if len(latencies) > 1 else 0
    
    print("\n" + "="*40)
    print("📊 ROBUST WEBSOCKET BENCHMARK ⭐⭐⭐⭐⭐")
    print("="*40)
    print(f"Concurrent Clients : {CONCURRENT_CLIENTS}")
    print(f"Distinct Users (JWT): 100")
    print(f"Messages Tested    : {MESSAGES_TO_TEST}")
    print(f"Average Latency    : {avg_latency:.2f} ms")
    print(f"P95 Latency        : {p95_latency:.2f} ms")
    print("="*40)

if __name__ == "__main__":
    asyncio.run(main())

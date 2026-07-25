@echo off
echo ========================================================
echo 🚀 LAUNCHING DISTRIBUTED ENTERPRISE CHAT NETWORK 🚀
echo ========================================================
echo Starting Node 1 on port 8000...
start "Node 1 - Port 8000" cmd /c "uvicorn app.main:app --host 127.0.0.1 --port 8000"

echo Starting Node 2 on port 8001...
start "Node 2 - Port 8001" cmd /c "uvicorn app.main:app --host 127.0.0.1 --port 8001"

echo Starting Node 3 on port 8002...
start "Node 3 - Port 8002" cmd /c "uvicorn app.main:app --host 127.0.0.1 --port 8002"

echo Starting Node 4 on port 8003...
start "Node 4 - Port 8003" cmd /c "uvicorn app.main:app --host 127.0.0.1 --port 8003"

echo.
echo All 4 nodes are booting up! 
echo They are independently running, but connected via Redis Pub/Sub.
echo.
echo Please open 4 browser windows and navigate to:
echo User 1: http://localhost:8000
echo User 2: http://localhost:8001
echo User 3: http://localhost:8002
echo User 4: http://localhost:8003
echo.
pause

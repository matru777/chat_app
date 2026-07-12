import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app

@pytest.mark.asyncio
async def test_health_check():
    """
    Tests that the /health endpoint is alive and returns the correct status.
    """
    # We use ASGITransport to bypass the network entirely.
    # It talks directly to FastAPI's internal memory!
    transport = ASGITransport(app=app)
    
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Simulate a user sending a GET request to /health
        response = await client.get("/health")
        
        # 1. Assert that the server responded with a 200 OK status code
        assert response.status_code == 200
        
        # 2. Assert that the JSON body matches what we expect
        data = response.json()
        assert data["status"] == "ok"
        assert "project" in data

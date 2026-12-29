# TestClient: A FastAPI utility that simulates API requests without starting a live server.
from fastapi.testclient import TestClient

# Import the app instance from our main.py server script
from main import app

# Create a test client session linked to our application
client = TestClient(app)

# 1. TEST THE HEALTH CHECK ENDPOINT
# Why? We must ensure the API server boots cleanly and returns correct system statuses.
def test_health_check_endpoint():
    """
    Sends a GET request to the root URL and asserts that the response
    is healthy and matches our expected JSON schema.
    """
    # Simulate a GET request to "/"
    response = client.get("/")
    
    # Assert that the HTTP status code is 200 (OK)
    assert response.status_code == 200
    
    # Extract the JSON payload response
    data = response.json()
    
    # Assert that the values match our system configuration
    assert data["status"] == "healthy"
    assert "database_connected" in data
    assert data["database_connected"] is True


# 2. TEST INVALID FILE UPLOAD BLOCKS
# Why? We must verify that our guardrails block bad files (like PNG or EXE) from reaching the DB.
def test_invalid_file_upload_blocks():
    """
    Attempts to upload an unsupported image file and asserts that
    the FastAPI server blocks it with a 400 Bad Request error.
    """
    # Simulate an upload payload containing a fake PNG image file
    file_payload = {
        "file": ("malicious_script.png", b"fake_image_bytes", "image/png")
    }
    
    # Send a POST request to our upload endpoint
    response = client.post("/upload", files=file_payload)
    
    # Assert that the server successfully blocked the request with a 400 error code
    assert response.status_code == 400
    
    # Assert that the error message describes the format violation
    assert "Unsupported file format" in response.json()["detail"]
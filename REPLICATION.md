# Technical Replication Guide: Production-Ready Local RAG System

This guide provides the complete blueprint to build and deploy a secure, local multi-format RAG application on macOS.

## Step 1: Directory Setup & Virtual Environment
Open your macOS terminal and execute:
```bash
# 1. Create project directories
mkdir custom-rag-app && cd custom-rag-app
mkdir db documents

# 2. Instantiate and activate a Python virtual environment
python3 -m venv venv
source venv/bin/activate

# 3. Upgrade pip to prevent package compilation conflicts
pip install --upgrade pip
```

## Step 2: Configure Project Files
Create the following five files in your root directory ('custom-rag-app/'):

### 1. requirements.txt
```text
fastapi
uvicorn
chromadb
ollama
pymupdf
streamlit
pytest
httpx
```

Execute the installation:
```bash
pip install -r requirements.txt
```

### 2. .gitignore
```text
venv/
db/
tracker.db
__pycache__/
.pytest_cache/
*.pdf
documents/*.txt
!requirements.txt
```

### 3. embed.py
```python
import os
import pymupdf
import chromadb

# Initialize local disk-persisted database
chroma_client = chromadb.PersistentClient(path="./db")
collection = chroma_client.get_or_create_collection(name="docs")

def split_text_into_chunks(text, chunk_size=500, overlap=50):
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end]
        chunks.append(chunk)
        start += chunk_size - overlap
    return chunks

def process_documents_from_folder(folder_path):
    for file_name in os.listdir(folder_path):
        file_path = os.path.join(folder_path, file_name)
        if os.path.isdir(file_path):
            continue

        _, ext = os.path.splitext(file_name)
        ext = ext.lower()
        raw_text = ""

        if ext == ".pdf":
            # Using clean, modern PyMuPDF syntax (no legacy 'fitz' namespaces)
            doc = pymupdf.open(file_path)
            for page in doc:
                raw_text += page.get_text() + "\n"
        elif ext == ".txt":
            with open(file_path, "r", encoding="utf-8") as f:
                raw_text = f.read()
        else:
            continue

        if raw_text.strip():
            chunks = split_text_into_chunks(raw_text)
            documents_to_add = []
            ids_to_add = []
            for index, chunk in enumerate(chunks):
                documents_to_add.append(chunk)
                ids_to_add.append(f"{file_name}-chunk-{index}")

            collection.add(documents=documents_to_add, ids=ids_to_add)
            print(f"Saved {file_name} to ChromaDB.")

if __name__ == "__main__":
    process_documents_from_folder("./documents")
```

### 4. main.py
```python
import os
from fastapi import FastAPI, UploadFile, File, HTTPException
import pymupdf
import chromadb
import ollama

app = FastAPI(title="Secure Local RAG API", version="1.0.0")

chroma_client = chromadb.PersistentClient(path="./db")
collection = chroma_client.get_or_create_collection(name="docs")

def split_text_into_chunks(text, chunk_size=500, overlap=50):
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end]
        chunks.append(chunk)
        start += chunk_size - overlap
    return chunks

@app.get("/")
def health_check():
    return {"status": "healthy", "database_connected": True}

@app.post("/upload")
def upload_document(file: UploadFile = File(...)):
    try:
        _, ext = os.path.splitext(file.filename)
        ext = ext.lower()
        if ext not in [".pdf", ".txt"]:
            raise HTTPException(status_code=400, detail="Unsupported file format.")

        file_bytes = file.file.read()
        raw_text = ""

        if ext == ".pdf":
            doc = pymupdf.open(stream=file_bytes, filetype="pdf")
            for page in doc:
                raw_text += page.get_text() + "\n\n"
        elif ext == ".txt":
            raw_text = file_bytes.decode("utf-8")

        if not raw_text.strip():
            raise HTTPException(status_code=400, detail="File contains no readable text.")

        chunks = split_text_into_chunks(raw_text)
        documents_to_add = []
        ids_to_add = []
        for index, chunk in enumerate(chunks):
            documents_to_add.append(chunk)
            ids_to_add.append(f"user-upload-{file.filename}-chunk-{index}")

        collection.add(documents=documents_to_add, ids=ids_to_add)
        return {"status": "success", "chunks_processed": len(chunks)}

    except HTTPException as he:
        # Re-raise explicit HTTP exceptions to prevent them from turning into 500 crashes
        raise he
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/query")
def query_rag_system(user_question: str):
    try:
        search_results = collection.query(query_texts=[user_question], n_results=1)
        context = search_results["documents"][0][0] if search_results["documents"] else ""
        response = ollama.generate(
            model="tinyllama",
            prompt=f"Context:\n{context}\n\nQuestion: {user_question}\n\nAnswer clearly and concisely:"
        )
        return {"answer": response["response"]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
```

### 5. app.py
```python
import os
import streamlit as st
import requests

st.set_page_config(page_title="Local AI Assistant", layout="wide")
BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000")

with st.sidebar:
    st.title("📂 Document Center")
    uploaded_file = st.file_uploader("Upload PDF or TXT:", type=["pdf", "txt"])
    if st.button("🚀 Upload & Ingest"):
        if uploaded_file:
            with st.spinner("Processing..."):
                files = {"file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type)}
                response = requests.post(f"{BACKEND_URL}/upload", files=files)
                if response.status_code == 200:
                    st.success("Uploaded successfully!")
                else:
                    st.error("Upload failed.")

st.title("💬 RAG Chatbot")
if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.write(msg["content"])

if user_prompt := st.chat_input("Type your question..."):
    with st.chat_message("user"):
        st.write(user_prompt)
    st.session_state.messages.append({"role": "user", "content": user_prompt})

    with st.chat_message("assistant"):
        response = requests.post(f"{BACKEND_URL}/query", params={"user_question": user_prompt})
        if response.status_code == 200:
            answer = response.json()["answer"]
            st.write(answer)
            st.session_state.messages.append({"role": "assistant", "content": answer})
```

## Step 3: Local Testing Setup
To prevent local path resolution bugs, run your tests using your virtual environment path explicitly:
```bash
# Create the test script
cat << 'EOF' > test_main.py
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_health_check_endpoint():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"

def test_invalid_file_upload_blocks():
    file_payload = {"file": ("bad_script.png", b"fake_bytes", "image/png")}
    response = client.post("/upload", files=file_payload)
    assert response.status_code == 400
EOF

# Run pytest inside your environment explicitly
python -m pytest test_main.py
```

## Step 4: Containerization Setup
Create three files:

### 1. Dockerfile.api
```dockerfile
FROM python:3.10-slim
WORKDIR /app
RUN apt-get update && apt-get install -y build-essential && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py .
EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### 2. Dockerfile.ui
```dockerfile
FROM python:3.10-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
EXPOSE 8501
CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
```

### 3. docker-compose.yml
```yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile.api
    ports:
      - "8000:8000"
    environment:
      - OLLAMA_HOST=http://host.docker.internal:11434
    volumes:
      - ./db:/app/db

  ui:
    build:
      context: .
      dockerfile: Dockerfile.ui
    ports:
      - "8501:8501"
    depends_on:
      - api
    environment:
      - BACKEND_URL=http://api:8000
```

Boot the containers with:
```bash
docker compose up --build
```

## Step 5: Local Kubernetes Cluster Setup (Minikube)
Deploying to Minikube requires two configurations:

### 1. k8s-api.yaml
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: rag-api-deployment
spec:
  replicas: 1
  selector:
    matchLabels:
      app: rag-api
  template:
    metadata:
      labels:
        app: rag-api
    spec:
      containers:
      - name: rag-api-container
        image: custom-rag-app-api:latest
        imagePullPolicy: Never
        ports:
        - containerPort: 8000
        env:
        - name: OLLAMA_HOST
          value: "http://host.minikube.internal:11434"
---
apiVersion: v1
kind: Service
metadata:
  name: rag-api-service
spec:
  selector:
    app: rag-api
  ports:
    - protocol: TCP
      port: 8000
      targetPort: 8000
```

### 2. k8s-ui.yaml
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: rag-ui-deployment
spec:
  replicas: 1
  selector:
    matchLabels:
      app: rag-ui
  template:
    metadata:
      labels:
        app: rag-ui
    spec:
      containers:
      - name: rag-ui-container
        image: custom-rag-app-ui:latest
        imagePullPolicy: Never
        ports:
        - containerPort: 8501
        env:
        - name: BACKEND_URL
          value: "http://rag-api-service:8000"
---
apiVersion: v1
kind: Service
metadata:
  name: rag-ui-service
spec:
  type: NodePort
  selector:
    app: rag-ui
  ports:
    - protocol: TCP
      port: 8501
      targetPort: 8501
```

Apply files and bypass loopback restrictions:
```bash
# 1. Load your local Docker images into Minikube's memory
minikube image load custom-rag-app-api
minikube image load custom-rag-app-ui

# 2. Deploy configurations
kubectl apply -f k8s-api.yaml
kubectl apply -f k8s-ui.yaml

# 3. FIX: Bind local Ollama to listen network-wide in the background
OLLAMA_HOST=0.0.0.0:11434 nohup ollama serve >/dev/null 2>&1 &

# 4. Open service portal on your Mac
minikube service rag-ui-service
```

## Step 6: GitHub Actions Workflow Setup
Create '.github/workflows/ci.yml':
```yaml
name: RAG Pipeline CI Guardrails

on:
  push:
    branches: [ main ]
  pull_request:
    branches: [ main ]

jobs:
  run-tests:
    runs-on: ubuntu-latest
    steps:
    - name: Checkout Code
      uses: actions/checkout@v4
    - name: Set up Python 3.10
      uses: actions/setup-python@v5
      with:
        python-version: '3.10'
    - name: Install Dependencies
      run: |
        python -m pip install --upgrade pip
        pip install -r requirements.txt
    - name: Run Pytest Suite
      run: |
        python -m pytest test_main.py

  build-docker-containers:
    needs: run-tests
    runs-on: ubuntu-latest
    steps:
    - name: Checkout Code
      uses: actions/checkout@v4
    - name: Build API Image
      run: docker build -f Dockerfile.api -t rag-api-test:latest .
    - name: Build UI Image
      run: docker build -f Dockerfile.ui -t rag-ui-test:latest .
```

## Step 7: Local Pre-Commit Hooks & Security Verification
To prevent committing secrets, raw data backups, or unformatted YAML manifests, configure local pre-commit hooks:

1. Install the pre-commit framework:
   pip install pre-commit

2. Create a configuration file named '.pre-commit-config.yaml' in your root folder:
   repos:
     - repo: https://github.com/pre-commit/pre-commit-hooks
       rev: v4.5.0
       hooks:
         - id: check-added-large-files
           args: ['--maxkb=500']
         - id: detect-private-key
         - id: end-of-file-fixer
         - id: trailing-whitespace

     - repo: https://github.com/PyCQA/bandit
       rev: 1.7.5
       hooks:
         - id: bandit
           args: ["-iii", "-ll"]
           additional_dependencies: ["pbr"] # Prevents build environment isolation errors

3. Bind the configuration to Git:
   pre-commit install

4. Run a manual sweep to format current files:
   pre-commit run --all-files

   ## Step 8: Container Security Auditing with Trivy
To ensure your packaged services are secure, implement image vulnerability scanning:

1. Install Trivy on macOS using Homebrew:
   brew install aquasecurity/trivy/trivy

2. Execute a manual scan on your local API container:
   trivy image custom-rag-app-api:latest

3. Add automated cloud scanning steps to your '.github/workflows/ci.yml' workflow under the 'build-docker-containers' job:
   - name: Run Trivy Vulnerability Scan
     uses: aquasecurity/trivy-action@master
     with:
       image-ref: 'rag-api-test:latest'
       format: 'table'
       exit-code: '1' # Fails build on CRITICAL/HIGH leaks
       severity: 'CRITICAL,HIGH'

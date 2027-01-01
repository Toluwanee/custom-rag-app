# Production-Grade Local RAG API: System Architecture & Orchestration Study

This repository hosts a modular, self-contained, and highly resilient local Retrieval-Augmented Generation (RAG) system. The project demonstrates advanced system design, local infrastructure orchestration, strict network boundaries, and rigorous CI/CD guardrails.

---

## 1. System Design Architecture
The application is structured into decoupled microservices to separate concerns and ensure independent scaling:

```
[ User Browser ]
       │
       ▼ (NodePort)
┌───────────────────────────┐
│     Streamlit UI Pod      │
└─────────────┬─────────────┘
              │ (Kubernetes Service Discovery)
              ▼ (ClusterIP:8000)
┌───────────────────────────┐
│      FastAPI API Pod      │
└─────────────┬─────────────┘
              │
      ┌───────┴───────┐
      ▼               ▼
┌───────────┐   ┌────────────────────────────────┐
│ ChromaDB  │   │ Host-bound Local Ollama Engine │
│ (Volume)  │   │ (Bridged via 0.0.0.0 binding)  │
└───────────┘   └────────────────────────────────┘
```

---

## 2. Architectural Decisions & Technical Trade-offs

### Ingestion Format Standardization (PDF & TXT) vs. Multi-Parser Bloat
- **Decision:** Restricted the ingestion pipeline to parse only standard '.pdf' and '.txt' structures, requiring users to pre-convert files (like DOCX or EPUB) before uploading.
- **Trade-off:** While multi-parser setups offer out-of-the-box support for multiple file formats, they introduce heavy system dependencies and security vulnerabilities (e.g., zip-bomb risks in DOCX XML parsers). Restricting formats keeps our container base-layers lightweight and highly stable.

### In-Memory Stream Processing vs. Temporary Local Disk Writes
- **Decision:** Configured the '/upload' endpoint to parse raw bytes directly in-memory using 'pymupdf.open(stream=file_bytes)' rather than writing files to the local container disk.
- **Trade-off:** In-memory streaming increases container RAM utilization slightly during massive file uploads, but completely avoids local disk storage dependencies, removes file cleanup race conditions, and satisfies stateless microservice requirements.

### Isolated User Workspaces (Dynamic Database Collections)
- **Decision:** Dynamically creates isolated ChromaDB collections based on the active username workspace parameter.
- **Trade-off:** Storing documents in separate namespaces prevents data leakage between users, keeping the pipeline secure and scalable without requiring a heavy, centralized user-management database.

---

## 3. Resilience & Error-Handling Engineering

### FastAPI Exception Interception
During development, a critical bug was solved where a generic 'except Exception' handler was catching FastAPI's explicit validation exceptions and converting them into 500 Internal Server Errors.
- **The Fix:** Implemented a specific 'except HTTPException as he: raise he' catch block ahead of the generic error handler. This ensures validation errors (like 400 Bad Request on invalid file types) are returned correctly to the client with their explicit context, preserving API integrity.

### Mac Loopback Networking Bypass (Minikube to Local Host)
By default, the Ollama service only binds to '127.0.0.1:11434' on macOS, making it invisible to external virtual environments and Kubernetes clusters.
- **The Fix:** Resolved the loopback barrier by stopping the desktop application and running Ollama on all interfaces:
  OLLAMA_HOST=0.0.0.0:11434 nohup ollama serve >/dev/null 2>&1 &
This allows the Kubernetes pod running inside Minikube to successfully route inference queries through the cluster bridge to 'host.minikube.internal:11434'.

---

## 4. DevOps, Automation, and Security Guardrails

### Multi-Stage Containerization
Both application layers run on 'python:3.10-slim' base images to reduce the vulnerability footprint and cloud deployment costs.
- **Build optimization:** We isolated build compilation utilities (build-essential) and purged them within a single layer execution ('rm -rf /var/lib/apt/lists/*'), keeping the final API image lightweight.
- **Data Persistence:** Bound local './db' directory states using Docker volumes, preventing database resets when containers are restarted or scaled.

### CI/CD Quality Control Gates
The GitHub Actions workflow enforces a strict dependency chain:
1. **Quality Gates:** Unit tests (test_main.py) verify endpoints using FastAPI's TestClient and HTTPX.
2. **Build Safety:** Docker images are compiled *only* if the test runner returns success. This guarantees that broken code can never be packaged for deployment.
3. **Repository Cleanliness:** A carefully engineered '.gitignore' unignores 'requirements.txt' while protecting private local files (like DB secrets and raw TXT files) from being leaked to the public repository.

### Shifting Security Left: Pre-Commit Hook Scanning
- **The Design:** Added a local pre-commit hook phase to catch vulnerabilities inside our IDE instead of waiting for public cloud actions to find them.
- **Why it matters:** It stops developers from pushing private access tokens, raw document text backups, or poorly formatted manifests.
- **Mitigation Action:** Integrated 'Bandit' to audit our FastAPI application for common Python flaws, using custom overrides ('pbr' environment isolation packages) to secure build consistency across macOS environments.

### Automated Vulnerability Management (Static Application Security Testing)
- **The Design:** We integrated 'Trivy' as a quality gate inside our CI/CD pipeline.
- **Why it matters:** Container security is a critical requirement in corporate environments. Preventing high or critical vulnerabilities from reaching production protects the host cluster from container breakout exploits.
- **Mitigation Action:** The pipeline triggers a static analysis scan on our built Docker layers. If any package contains unpatched critical software vulnerabilities, the pipeline exits with code 1, automatically blocking the deploy candidate.

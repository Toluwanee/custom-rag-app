# NextWork Learning Guide: Multi-Format Local RAG Application

## Phase 1: Local RAG Pipeline Setup
- **What:** We built an offline ingestion script (embed.py) and a real-time web server (main.py) to read PDF and TXT files and answer questions about them.
- **Why:** Business users need a secure way to feed their custom manuals to an AI. Standardizing on clean PDF and TXT files keeps the backend fast, simple, and safe from crashing on bloated file formats.
- **How:** PyMuPDF parses the PDF files directly. A sliding character window splits the text into 500-character chunks with a 50-character overlap to keep sentences intact. ChromaDB saves these blocks onto your Mac's hard drive, and FastAPI coordinates query calls to a local Ollama model.
- **What to Capture:** Open 'http://127.0.0.1:8000/docs' in your browser and run a GET '/' health check. Ensure the JSON response displays a "healthy" status!

## Phase 2: Containerization with Docker Compose
- **What:** We packaged our frontend interface (Streamlit) and backend server (FastAPI) into two isolated Docker containers.
- **Why:** Applications run differently on different machines due to version conflicts. Docker wraps your code, libraries, and operating system into one standard container that runs exactly the same way on any computer in the world.
- **How:** We wrote two Dockerfiles using the 'python:3.10-slim' base image. We then configured 'docker-compose.yml' to spin them up simultaneously, mounting your local './db' folder so database embeddings are not lost when containers restart.
- **What to Capture:** Run 'docker ps' in your terminal. Verify that both the API and UI containers are active, healthy, and running side-by-side.

## Phase 3: Deployment to Kubernetes (Minikube)
- **What:** We deployed our containers to a local Kubernetes cluster managed by Minikube.
- **Why:** In production, single servers fail. Kubernetes automatically monitors your application pods. If a container crashes or gets overloaded, Kubernetes instantly schedules a replacement pod to handle user traffic.
- **How:** We wrote declarative YAML manifest files describing our Deployments and Services. We configured an 'imagePullPolicy: Never' to load local images and used 'host.minikube.internal' to bridge the cluster database to your Mac's host-running Ollama app.
- **What to Capture:** Execute 'kubectl get pods' in your terminal. Take a screenshot showing both 'rag-api-deployment' and 'rag-ui-deployment' pods in the 'Running' state.

## Phase 4: Automated CI/CD Guardrails
- **What:** We built an automated continuous integration pipeline using GitHub Actions.
- **Why:** When multiple developers contribute to a repository, they can accidentally break the code. CI/CD pipelines catch errors and stop broken builds from reaching live production users.
- **How:** We wrote 'test_main.py' using pytest to run unit tests on our server endpoints. We then configured '.github/workflows/ci.yml' to run these tests automatically on every code push, compiling our Docker images only if all tests pass.
- **What to Capture:** Click on the 'Actions' tab in your GitHub repository. Capture the green checkmarks confirming that the automated 'run-tests' and 'build-docker-containers' jobs completed successfully!

## Phase 5: Local Pre-Commit Security Guardrails
- **What:** We integrated local git hooks using the pre-commit framework, including the Bandit security scanner.
- **Why:** Waiting for a remote GitHub Actions server to find formatting errors or exposed passwords is too slow. Running security checks directly on your Mac prevents bad commits before they ever leave your machine.
- **How:** Git runs pre-commit checks locally before executing any commit. If Bandit detects security flaws in your code, or if a configuration file is missing a trailing newline, Git blocks the save and alerts you instantly.
- **What to Capture:** Run 'pre-commit run --all-files' in your terminal. Verify that check-added-large-files, detect-private-key, end-of-file-fixer, and bandit show green 'Passed' statuses.


## Phase 6: Automated Container Vulnerability Scanning
- **What:** We integrated Trivy, an open-source security scanner, into both our local terminal and our remote GitHub Actions pipeline.
- **Why:** Docker containers run on mini-operating systems that can contain old, insecure code packages. Scanning our container images ensures we catch and patch security bugs before they are deployed to production servers.
- **How:** Trivy compares the list of packages inside our Dockerfiles against a public database of known software flaws. By setting 'exit-code: 1' in our pipeline, we ensure GitHub will block any deployment that contains High or Critical vulnerabilities.
- **What to Capture:** Run 'trivy image custom-rag-app-api:latest' on your Mac. Capture the output summary table showing that your slim image is highly secure and clean!

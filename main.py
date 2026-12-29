# os: A built-in Python module. We use it to parse file extensions.
import os

# FastAPI modules:
# - FastAPI: The core framework for our web server.
# - UploadFile: Allows our server to receive physical files over the network safely.
# - File: Tells FastAPI that the endpoint parameters should receive actual raw files.
# - HTTPException: Let's us send clear error codes (like 400 Bad Request) back to the user.
from fastapi import FastAPI, UploadFile, File, HTTPException

# pymupdf: We import this to parse uploaded PDFs inside our API in memory.
import pymupdf

# chromadb: Our vector database library.
import chromadb

# ollama: Allows our python backend to send instructions to the local tinyllama model.
import ollama

# 1. INITIALIZE WEB APPLICATION
# We set up metadata to make our interactive Swagger UI clear and professional.
app = FastAPI(
    title="Unified Automated RAG API",
    description="A production-ready RAG API supporting real-time PDF and TXT uploads.",
    version="1.0.0"
)

# 2. INITIALIZE DATABASE CLIENT
# We establish connection to the same local hard drive database directory.
chroma_client = chromadb.PersistentClient(path="./db")
collection = chroma_client.get_or_create_collection(name="docs")


# Helper Function: Text Chunking
# Why helper? Reusing this function ensures uploaded files are cut exactly like our offline script.
def split_text_into_chunks(text, chunk_size=500, overlap=50):
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end]
        chunks.append(chunk)
        start += chunk_size - overlap
    return chunks


# 3. DEFINE HEALTH CHECK ENDPOINT
# Allows our automated systems to verify that the server is alive and healthy.
@app.get("/")
def health_check():
    return {
        "status": "healthy",
        "supported_formats": [".pdf", ".txt"],
        "database_connected": True
    }


# 4. NEW ENDPOINT: AUTOMATED FILE UPLOAD
# Why POST? Uploading files creates new entries in our database.
@app.post("/upload")
def upload_document(file: UploadFile = File(...)):
    """
    Accepts a PDF or TXT file over the network, extracts the text,
    splits it into structured chunks, and stores it in ChromaDB instantly.
    """
    try:
        # Step A: Validate the file extension.
        # Why? We must block unsupported file types (like images or music) from breaking our database.
        _, ext = os.path.splitext(file.filename)
        ext = ext.lower()
        
        if ext not in [".pdf", ".txt"]:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file format: {ext}. We only accept .pdf and .txt files."
            )

        # Step B: Read the file content.
        # Why read()? Files uploaded over the network come as binary streams. We load them to read the raw bytes.
        file_bytes = file.file.read()
        raw_text = ""

        # Step C: Parse the document based on its extension.
        if ext == ".pdf":
            # Why pymupdf.open()? It allows us to open the PDF directly from raw bytes in memory.
            # This is much faster because we don't have to save the file to your hard drive first!
            doc = pymupdf.open(stream=file_bytes, filetype="pdf")
            for page in doc:
                # We add double newlines between pages to keep a clean, structured layout.
                raw_text += page.get_text() + "\n\n"
        
        elif ext == ".txt":
            # Plain text bytes are simply decoded to standard Python strings using UTF-8.
            raw_text = file_bytes.decode("utf-8")

        # Step D: Verify that we successfully extracted some text.
        if not raw_text.strip():
            raise HTTPException(
                status_code=400,
                detail="The uploaded file contains no readable text."
            )

        # Step E: Slice our extracted text into structured chunks.
        chunks = split_text_into_chunks(raw_text)

        documents_to_add = []
        ids_to_add = []

        # Step F: Generate unique database keys.
        # We combine the user's file name and index numbers to prevent naming conflicts.
        for index, chunk in enumerate(chunks):
            documents_to_add.append(chunk)
            ids_to_add.append(f"user-upload-{file.filename}-chunk-{index}")

        # Step G: Save to our ChromaDB collection.
        # ChromaDB automatically creates math embeddings for these new chunks in the background!
        collection.add(
            documents=documents_to_add,
            ids=ids_to_add
        )

        return {
            "status": "success",
            "filename": file.filename,
            "chunks_processed": len(chunks),
            "message": "Knowledge base updated successfully!"
        }

    except HTTPException as he:
        # Re-raise the HTTPException so FastAPI returns the correct 400 status code
        raise he
    except Exception as e:
        # Handle actual unexpected errors as 500 status codes
        raise HTTPException(
            status_code=500,
            detail=f"Failed to process file: {str(e)}"
        )


# 5. DEFINE QUERY ENDPOINT
@app.post("/query")
def query_rag_system(user_question: str):
    """
    Searches ChromaDB and uses local Ollama with tinyllama to answer user questions.
    """
    try:
        search_results = collection.query(
            query_texts=[user_question],
            n_results=1
        )
        
        context = ""
        if search_results and search_results["documents"] and search_results["documents"][0]:
            context = search_results["documents"][0][0]

        response = ollama.generate(
            model="tinyllama",
            prompt=f"Context:\n{context}\n\nQuestion: {user_question}\n\nAnswer clearly and concisely:"
        )

        return {
            "question": user_question,
            "context_retrieved": context,
            "answer": response["response"]
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"An error occurred in the RAG pipeline: {str(e)}"
        )
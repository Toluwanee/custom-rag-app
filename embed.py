# os: A built-in Python module. We use it to read files from our computer's folder system.
import os

# pymupdf: We now import pymupdf directly instead of 'fitz' to prevent deprecation warnings.
import pymupdf

# chromadb: This is our vector database library. It stores our text chunks and search keys.
import chromadb

# 1. SETUP CHROMADB STORAGE
# Persisting writes the database files to the './db' folder on our hard drive so it stays saved permanently.
chroma_client = chromadb.PersistentClient(path="./db")

# This gets the "docs" collection if it already exists, or creates a new one if this is our first run.
collection = chroma_client.get_or_create_collection(name="docs")


# 2. DEFINE THE TEXT SPLITTING (CHUNKING) FUNCTION
# Breaking down a massive PDF book into smaller paragraphs (chunks) makes searching faster and more accurate.
def split_text_into_chunks(text, chunk_size=500, overlap=50):
    """
    Splits a long block of text into smaller blocks of characters.
    - chunk_size: The target character length of each chunk.
    - overlap: How many characters to copy from the previous chunk to maintain context.
    """
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end]
        chunks.append(chunk)
        start += chunk_size - overlap
    return chunks


# 3. DEFINE THE PDF INGESTION FUNCTION
# Using pymupdf.open() directly matches the newest recommended library usage.
def process_pdfs_from_folder(folder_path):
    """
    Scans the folder for PDFs, extracts their text, chunks them, and adds them to ChromaDB.
    """
    for file_name in os.listdir(folder_path):
        if file_name.endswith(".pdf"):
            file_path = os.path.join(folder_path, file_name)
            print(f"Reading file: {file_name}...")

            # Open the PDF document using the modern pymupdf library call
            doc = pymupdf.open(file_path)
            full_text = ""

            # Extract text from every page of the PDF
            for page in doc:
                full_text += page.get_text()

            # Split the extracted text into manageable chunks
            chunks = split_text_into_chunks(full_text)
            print(f"Split {file_name} into {len(chunks)} chunks.")

            documents_to_add = []
            ids_to_add = []

            for index, chunk in enumerate(chunks):
                documents_to_add.append(chunk)
                ids_to_add.append(f"{file_name}-chunk-{index}")

            # Save the chunks to our database collection
            collection.add(
                documents=documents_to_add,
                ids=ids_to_add
            )
            print(f"Successfully saved {file_name} chunks to ChromaDB!")


if __name__ == "__main__":
    documents_folder = "./documents"
    process_pdfs_from_folder(documents_folder)
    print("All documents processed successfully!")

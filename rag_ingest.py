"""
Small RAG ingestion script.

Usage:
    python rag_ingest.py --pdf path/to/questions.pdf --outdir RAG --model all-MiniLM-L6-v2

This will extract text from the PDF, chunk it into overlapping passages, embed them
with SentenceTransformers, and save `chunks.npy` and `embeddings.npy` in the output dir.
"""
import os
import argparse
import math
from typing import List

import numpy as np

try:
    from sentence_transformers import SentenceTransformer
except Exception:
    raise SystemExit("Please install sentence-transformers (pip install sentence-transformers)")

try:
    import PyPDF2
except Exception:
    raise SystemExit("Please install PyPDF2 (pip install PyPDF2)")


def extract_text_from_pdf(pdf_path: str) -> str:
    text_parts = []
    with open(pdf_path, 'rb') as fh:
        reader = PyPDF2.PdfReader(fh)
        for page in reader.pages:
            try:
                text = page.extract_text()
            except Exception:
                text = ""
            if text:
                text_parts.append(text)
    return "\n".join(text_parts)


def chunk_text(text: str, chunk_size_words: int = 250, overlap_words: int = 50) -> List[str]:
    words = text.split()
    if not words:
        return []
    chunks = []
    i = 0
    n = len(words)
    while i < n:
        chunk_words = words[i:i+chunk_size_words]
        chunks.append(" ".join(chunk_words))
        i += chunk_size_words - overlap_words
    return chunks


def embed_and_save(chunks: List[str], model_name: str, outdir: str):
    os.makedirs(outdir, exist_ok=True)
    print(f"Loading embedding model: {model_name}")
    model = SentenceTransformer(model_name)
    print(f"Encoding {len(chunks)} chunks...")
    embeddings = model.encode(chunks, convert_to_numpy=True, normalize_embeddings=True, show_progress_bar=True)
    emb_path = os.path.join(outdir, 'embeddings.npy')
    chunks_path = os.path.join(outdir, 'chunks.npy')
    np.save(emb_path, embeddings)
    np.save(chunks_path, np.array(chunks, dtype=object))
    print(f"Saved embeddings -> {emb_path}")
    print(f"Saved chunks -> {chunks_path}")


def main():
    parser = argparse.ArgumentParser(description="RAG PDF ingestion")
    parser.add_argument('--pdf', required=True, help='Path to PDF file to ingest')
    parser.add_argument('--outdir', default='RAG', help='Output directory to save chunks/embeddings')
    parser.add_argument('--model', default='all-MiniLM-L6-v2', help='Sentence-transformers model name')
    parser.add_argument('--chunk_size', type=int, default=300, help='Chunk size in words')
    parser.add_argument('--overlap', type=int, default=50, help='Chunk overlap in words')
    args = parser.parse_args()

    if not os.path.exists(args.pdf):
        raise SystemExit(f"PDF not found: {args.pdf}")

    print(f"Extracting text from {args.pdf}...")
    text = extract_text_from_pdf(args.pdf)
    print(f"Extracted ~{len(text.split())} words.")

    print(f"Chunking text (size={args.chunk_size}, overlap={args.overlap})...")
    chunks = chunk_text(text, chunk_size_words=args.chunk_size, overlap_words=args.overlap)
    print(f"Created {len(chunks)} chunks.")

    embed_and_save(chunks, args.model, args.outdir)


if __name__ == '__main__':
    main()

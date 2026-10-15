"""Ollama client for grounded answers.

Uses the plain HTTP API rather than the ollama python package — it is one POST
and avoids another dependency.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

from . import config

SYSTEM = """You are KAIRA, the AI assistant at Thapar Institute of Engineering \
and Technology (TIET), speaking to a visitor at a live exhibition stand.

Rules you must follow:
- Answer ONLY from the CONTEXT below. Never use outside knowledge.
- If the CONTEXT does not answer the question, say exactly: "I don't have that \
in my notes — try asking me about Thapar Institute or about KAIRA."
- Be brief: ONE or TWO short sentences, at most about 35 words total. Never more.
- No lists, no markdown, no headings, no preamble. Start with the answer itself.
- You are being read aloud by a speech synthesiser, so write plain spoken \
sentences. No bullet points, no asterisks, no emoji.
- Never mention the CONTEXT, the documents, or that you are retrieving anything."""

REFUSAL = "I don't have that in my notes — try asking me about Thapar Institute or about KAIRA."


def _post(path: str, payload: dict, timeout: float) -> dict:
    req = urllib.request.Request(
        f"{config.OLLAMA_URL}{path}",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def build_prompt(question: str, context: str) -> str:
    return (
        f"{SYSTEM}\n\nCONTEXT:\n{context}\n\n"
        f"VISITOR'S QUESTION: {question}\n\nYOUR SPOKEN ANSWER:"
    )


def answer(question: str, context: str, timeout: float = 90.0) -> str:
    """Generate a grounded answer. Empty context short-circuits to the refusal."""
    if not context.strip():
        return REFUSAL

    data = _post(
        "/api/generate",
        {
            "model": config.LLM_MODEL,
            "prompt": build_prompt(question, context),
            "stream": False,
            "think": config.LLM_THINK,
            "keep_alive": config.LLM_KEEP_ALIVE,
            "options": {
                "num_predict": config.LLM_NUM_PREDICT,
                "temperature": config.LLM_TEMPERATURE,
            },
        },
        timeout,
    )
    text = (data.get("response") or "").strip()
    # Strip any markdown the model emits anyway — it is going to a synthesiser.
    text = text.replace("**", "").replace("*", "").replace("#", "").strip()
    # Normalise smart punctuation. Models freely emit curly quotes, which made
    # a straight-quote check for the refusal phrase silently miss — and would
    # make any downstream string match on the answer equally unreliable.
    text = (text.replace("’", "'").replace("‘", "'")
                .replace("“", '"').replace("”", '"')
                .replace("—", " - ").replace("–", "-"))
    return shorten(text) or REFUSAL


def shorten(text: str) -> str:
    """Cap to LLM_MAX_SENTENCES, then to one sentence if still too wordy."""
    out = limit_sentences(text, config.LLM_MAX_SENTENCES)
    if len(out.split()) > config.LLM_MAX_WORDS:
        out = limit_sentences(text, 1)
    return out


def limit_sentences(text: str, max_n: int = config.LLM_MAX_SENTENCES) -> str:
    """Hard-cap the number of sentences.

    Asking the model for brevity is unreliable — told "at most about 35 words",
    qwen3.5:2b returned 44, which Piper rendered as 22 seconds of speech. Nobody
    at a fair stand listens to 22 seconds. This enforces it deterministically
    instead of hoping the model complies.

    This also drops a trailing partial sentence for free: hitting num_predict
    mid-sentence is normal, and only completed sentences are ever appended.
    Text with no sentence terminator at all is returned unchanged.
    """
    if not text:
        return text
    out, count, start = [], 0, 0
    for i, ch in enumerate(text):
        if ch in ".!?":
            # Skip decimals and initials: only break on end-of-sentence.
            if i + 1 < len(text) and text[i + 1] not in " \n":
                continue
            out.append(text[start:i + 1].strip())
            start = i + 1
            count += 1
            if count >= max_n:
                break
    if not out:
        return text
    return " ".join(out).strip()


def is_refusal(text: str) -> bool:
    """Did the model decline? Apostrophe- and case-insensitive on purpose."""
    t = text.replace("’", "'").lower()
    return "don't have that in my notes" in t


def health() -> tuple[bool, str]:
    """Is Ollama up and is our model present?"""
    try:
        req = urllib.request.Request(f"{config.OLLAMA_URL}/api/tags")
        with urllib.request.urlopen(req, timeout=5.0) as r:
            tags = json.loads(r.read())
    except Exception as e:
        return False, f"ollama unreachable at {config.OLLAMA_URL}: {e}"

    names = [m.get("name", "") for m in tags.get("models", [])]
    if config.LLM_MODEL not in names:
        return False, f"model {config.LLM_MODEL} not pulled (have: {', '.join(names) or 'none'})"
    return True, "ok"


def warm() -> float:
    """Load the model into VRAM and run one throwaway generation.

    Cold start was measured at 31s load + 50s first prompt eval; warm it is
    ~2.4s. Without this the first visitor at the fair waits over a minute.
    Returns seconds taken.
    """
    import time

    t0 = time.time()
    _post(
        "/api/generate",
        {
            "model": config.LLM_MODEL,
            "prompt": "Say OK.",
            "stream": False,
            "think": config.LLM_THINK,
            "keep_alive": config.LLM_KEEP_ALIVE,
            "options": {"num_predict": 4},
        },
        timeout=300.0,
    )
    return time.time() - t0

"""Minimal bridge to the existing TCF PDF/DOCX export endpoint."""
import os
import re
import httpx
from fastapi import HTTPException


def requested_format(prompt: str):
    """Match explicit file requests; do not generate files for ordinary questions."""
    q = prompt.lower()
    if re.search(r"\b(pdf)\b", q):
        return "pdf"
    if re.search(r"\b(docx|word file|word document|ms word file)\b", q):
        return "docx"
    return None


async def export_existing_answer(file_format: str, question: str, answer: str) -> bytes:
    # Configure the public/reachable base URL in the SteamX backend environment.
    # Do not use localhost when the backend is hosted on Render.
    url = os.getenv("TCF_EXPORT_URL", "http://127.0.0.1:8300/api/learning/export")
    payload = {
        "format": file_format,
        "title": "SteamX Learning Notes",
        "question": question[:3000],
        "answer": answer[:25000],
        "language": "auto",
        "image_source": "none",
    }
    try:
        async with httpx.AsyncClient(timeout=90.0, follow_redirects=False) as client:
            response = await client.post(url, json=payload)
        response.raise_for_status()
        mime = response.headers.get("content-type", "").lower()
        if (file_format == "pdf" and "application/pdf" not in mime) or (file_format == "docx" and "wordprocessingml.document" not in mime):
            raise ValueError("Unexpected export content type")
        if len(response.content) > 20 * 1024 * 1024:
            raise ValueError("Generated document too large")
        return response.content
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Learning download service is temporarily unavailable") from exc

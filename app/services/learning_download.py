"""Minimal bridge to the existing TCF PDF/DOCX export endpoint."""
import os
import re
import httpx
import logging
from fastapi import HTTPException

logger = logging.getLogger(__name__)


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
        # Ngrok free tunnels may return an HTML browser-warning page to API clients.
        # Skip only that interstitial; do not change the existing RAG routing.
        headers = {"ngrok-skip-browser-warning": "true"} if ".ngrok-free." in url.lower() else {}
        async with httpx.AsyncClient(timeout=90.0, follow_redirects=False) as client:
            response = await client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        mime = response.headers.get("content-type", "").lower()
        if (file_format == "pdf" and "application/pdf" not in mime) or (file_format == "docx" and "wordprocessingml.document" not in mime):
            raise ValueError("Unexpected export content type")
        if len(response.content) > 20 * 1024 * 1024:
            raise ValueError("Generated document too large")
        return response.content
    except (httpx.HTTPError, ValueError) as exc:
        # Log diagnostic metadata only; never print document contents or credentials.
        upstream = locals().get("response")
        logger.warning(
            "Learning export failed: error=%s upstream_status=%s content_type=%s ngrok_error=%s upstream_server=%s",
            type(exc).__name__,
            getattr(upstream, "status_code", "no response"),
            upstream.headers.get("content-type", "") if upstream is not None else "",
            upstream.headers.get("ngrok-error-code", "none") if upstream is not None else "no response",
            upstream.headers.get("server", "unknown") if upstream is not None else "no response",
        )
        raise HTTPException(status_code=502, detail="Learning download service is temporarily unavailable") from exc

"""Business logic for Gemini expense extraction and JSON persistence."""

from __future__ import annotations

import json
import logging
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol

from google.genai import types
from pydantic import ValidationError

from model_config import MODEL_NAME, SYSTEM_PROMPT, create_model_client
from schemas import Expense, ExtractionResult


DATA_FILE = Path(__file__).resolve().parent / "expenses.json"
MAX_MODEL_ATTEMPTS = 2
RETRY_DELAY_SECONDS = 1
SUPPORTED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
logger = logging.getLogger(__name__)


class UploadedImage(Protocol):
    """Minimum interface needed from Streamlit's uploaded file object."""

    type: str

    def getvalue(self) -> bytes: ...


def load_expenses() -> list[dict]:
    """Return saved expense records, refusing to overwrite unreadable data."""
    if not DATA_FILE.exists():
        return []

    try:
        records = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(_storage_read_error(exc)) from exc

    if not isinstance(records, list):
        raise RuntimeError(_storage_read_error("The file does not contain a JSON list."))
    return records


def append_expenses(items: list[Expense], raw_text: str, technician: str) -> int:
    """Append validated expenses using an atomic file replacement."""
    if not items:
        return 0

    records = load_expenses()
    saved_at = datetime.now(timezone.utc).isoformat()
    records.extend(_record_for(item, raw_text, technician, saved_at) for item in items)

    temporary_file = DATA_FILE.with_suffix(".json.tmp")
    temporary_file.write_text(
        json.dumps(records, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    temporary_file.replace(DATA_FILE)
    return len(items)


def extract_expenses(text: str, images: list[UploadedImage]) -> ExtractionResult:
    """Extract expenses from text and optional receipt images."""
    client = create_model_client()
    response = _generate_with_retry(client, _build_contents(text, images))

    if not response.text:
        raise ValueError("Gemini returned no structured result. Please retry or send a clearer receipt.")
    return ExtractionResult.model_validate_json(response.text)


def _build_contents(text: str, images: list[UploadedImage]) -> list[str | types.Part]:
    contents: list[str | types.Part] = [
        text.strip() or "Inspect the attached receipt image(s) and extract reported expenses."
    ]
    for image in images:
        mime_type = image.type if image.type in SUPPORTED_IMAGE_TYPES else "image/jpeg"
        contents.append(types.Part.from_bytes(data=image.getvalue(), mime_type=mime_type))
    return contents


def _generate_with_retry(client, contents: list[str | types.Part]):
    for attempt in range(1, MAX_MODEL_ATTEMPTS + 1):
        try:
            return client.models.generate_content(
                model=MODEL_NAME,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    response_mime_type="application/json",
                    response_schema=ExtractionResult,
                    thinking_config=types.ThinkingConfig(thinking_level="MINIMAL"),
                    max_output_tokens=512,
                ),
            )
        except ValidationError:
            raise
        except Exception as exc:
            logger.exception("Gemini expense extraction failed")
            user_message = _model_error_message(exc)
            if user_message:
                raise RuntimeError(user_message) from exc

            if not _is_retryable_server_error(exc) or attempt == MAX_MODEL_ATTEMPTS:
                status = _error_status(exc) or type(exc).__name__
                raise RuntimeError(
                    f"Gemini request failed ({status}). Nothing was saved. Details: {exc}"
                ) from exc

            time.sleep(RETRY_DELAY_SECONDS)

    raise RuntimeError("Gemini request failed. Nothing was saved. Please try again.")


def _model_error_message(error: Exception) -> str | None:
    """Convert known Gemini failures into clear, actionable messages."""
    status = _error_status(error)
    details = str(error)

    if status == 504 or "DEADLINE_EXCEEDED" in details:
        return "Gemini took too long to process this message. Nothing was saved. Please retry shortly."

    if status == 429 or "RESOURCE_EXHAUSTED" in details:
        return (
            "Gemini quota or rate limit has been reached. Nothing was saved. "
            "Wait for the quota reset, or enable billing/increase the Gemini API quota in Google AI Studio."
        )

    if status in {400, 401, 403, 404}:
        return (
            f"Gemini rejected the request (HTTP {status}). Check the model name, API key, "
            f"and supported generation settings. Details: {details}"
        )

    return None


def _error_status(error: Exception) -> int | None:
    status = getattr(error, "code", None) or getattr(error, "status_code", None)
    return status if isinstance(status, int) else None


def _is_retryable_server_error(error: Exception) -> bool:
    status = _error_status(error)
    return status is not None and 500 <= status < 600


def _record_for(item: Expense, raw_text: str, technician: str, saved_at: str) -> dict:
    return {
        "id": str(uuid.uuid4()),
        "technician": technician,
        **item.model_dump(mode="json"),
        "source_message": raw_text,
        "saved_at": saved_at,
    }


def _storage_read_error(error: Exception | str) -> str:
    return (
        f"Could not safely read {DATA_FILE.name}; existing data was left untouched. "
        f"Please restore or repair the file before saving more expenses. Details: {error}"
    )

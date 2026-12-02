from functools import lru_cache
import time
import random
from typing import Callable, Iterator, TypeVar

from google import genai
from google.genai import types

from app.config import get_settings
from app.services.embedding_limits import EmbeddingBudgetExceeded, reserve_embedding_request


class LLMConfigurationError(RuntimeError):
    pass


class GeminiRequestError(RuntimeError):
    pass


T = TypeVar("T")


def _provider_error(exc: Exception, operation: str, model: str) -> GeminiRequestError:
    code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    try:
        code = int(code)
    except (TypeError, ValueError):
        pass
    kind = type(exc).__name__.lower()
    if code in (401, 403):
        message = "Gemini rejected the credentials or API access. Check GEMINI_API_KEY and the project's Gemini API access."
    elif code == 404:
        message = f"Gemini model '{model}' was not found or is unavailable. Update GEMINI_MODEL and restart the backend."
    elif code == 429:
        message = "Gemini rate limit or quota reached. Wait and retry, or check the project's API quota."
    elif code in (500, 502, 503, 504):
        message = "Gemini is temporarily unavailable. Wait briefly and retry the request."
    elif "connect" in kind or "timeout" in kind:
        message = "Could not connect to Gemini. Check the backend's network connection and retry."
    else:
        message = f"Gemini {operation} failed for model '{model}'. Check the model, API access, and service status."
    return GeminiRequestError(message)


def _status_code(exc: Exception):
    response = getattr(exc, "response", None)
    return getattr(exc, "code", None) or getattr(exc, "status_code", None) or getattr(response, "status_code", None)


def _call_with_retry(operation: str, model: str, call: Callable[[], T], before_attempt: Callable[[], None] | None = None) -> T:
    for attempt in range(3):
        try:
            if before_attempt:
                before_attempt()
            return call()
        except Exception as exc:
            if isinstance(exc, EmbeddingBudgetExceeded):
                raise GeminiRequestError(str(exc)) from exc
            code = _status_code(exc)
            try:
                code = int(code)
            except (TypeError, ValueError):
                pass
            kind = type(exc).__name__.lower()
            retryable = code in (429, 500, 502, 503, 504) or "connect" in kind or "timeout" in kind
            if retryable and attempt < 2:
                retry_after = getattr(getattr(exc, "response", None), "headers", {}).get("Retry-After")
                try:
                    delay = float(retry_after) if retry_after else 0
                except (TypeError, ValueError):
                    delay = 0
                delay = max(delay, min(60, (1.5 if code == 429 else 0.75) * (2 ** attempt)))
                time.sleep(delay + random.uniform(0, min(1, delay * 0.2)))
                continue
            raise _provider_error(exc, operation, model) from exc
    raise GeminiRequestError(f"Gemini {operation} failed for model '{model}'.")


@lru_cache
def client():
    key = get_settings().gemini_api_key
    if not key:
        raise LLMConfigurationError("Gemini is not configured. Set GEMINI_API_KEY in your environment.")
    return genai.Client(
        api_key=key,
        http_options=types.HttpOptions(
            timeout=45_000,
            retry_options=types.HttpRetryOptions(attempts=1),
        ),
    )


def iter_embedding_batches(texts: list[str]) -> Iterator[tuple[int, list[list[float]]]]:
    if not texts:
        return
    api = client()
    model = get_settings().gemini_embedding_model
    batch_size = max(1, min(100, get_settings().gemini_embedding_batch_size))
    for start in range(0, len(texts), batch_size):
        batch_texts = texts[start:start + batch_size]
        response = _call_with_retry("embedding", model, lambda: api.models.embed_content(model=model, contents=batch_texts, config=types.EmbedContentConfig(task_type="RETRIEVAL_DOCUMENT")), before_attempt=reserve_embedding_request)
        batch = [item.values for item in response.embeddings or []]
        if len(batch) != len(batch_texts) or any(not vector for vector in batch):
            raise GeminiRequestError("Gemini returned an incomplete embedding response. Retry the upload.")
        yield start, batch


def embed_texts(texts: list[str]) -> list[list[float]]:
    return [vector for _, batch in iter_embedding_batches(texts) for vector in batch]


def embed_query(query: str) -> list[float]:
    model = get_settings().gemini_embedding_model
    response = _call_with_retry("query embedding", model, lambda: client().models.embed_content(
            model=model,
            contents=query,
            config=types.EmbedContentConfig(task_type="RETRIEVAL_QUERY"),
        ), before_attempt=reserve_embedding_request)
    if not response.embeddings or not response.embeddings[0].values:
        raise GeminiRequestError("Gemini returned an empty query embedding. Retry the question.")
    return response.embeddings[0].values


def generate(prompt: str) -> str:
    model = get_settings().gemini_model
    response = _call_with_retry("generation", model, lambda: client().models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.2),
        ))
    if not response.text:
        raise GeminiRequestError("Gemini returned an empty response. Check the prompt and model response state.")
    return response.text.strip()

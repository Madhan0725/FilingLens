import json
import logging
import re
import time
from django.conf import settings
from groq import APIConnectionError, APIError, APITimeoutError, Groq, RateLimitError
from pydantic import ValidationError
from apps.ai.providers.base import LLMProvider, LLMProviderError, StructuredFinancialAnswer

logger = logging.getLogger(__name__)

INSUFFICIENT_MSG = (
    "I could not find sufficient evidence in the uploaded documents to answer this question."
)

JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)


def _extract_json_object(raw_text: str) -> dict:
    cleaned = (raw_text or "").strip()
    if cleaned.startswith("{"):
        return json.loads(cleaned)
    match = JSON_BLOCK_RE.search(cleaned)
    if match:
        return json.loads(match.group(1))
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end > start:
        return json.loads(cleaned[start : end + 1])
    raise ValueError("Response did not contain a valid JSON object.")


class GroqProvider(LLMProvider):
    provider_name = "groq"

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        timeout: int | None = None,
        max_retries: int | None = None,
    ):
        self.api_key = (api_key if api_key is not None else settings.GROQ_API_KEY).strip()
        self.model = (model if model is not None else settings.GROQ_MODEL).strip()
        self.timeout = timeout if timeout is not None else settings.GROQ_TIMEOUT_SECONDS
        self.max_retries = max_retries if max_retries is not None else settings.GROQ_MAX_RETRIES

    def is_configured(self) -> bool:
        return bool(self.api_key and self.model)

    def _build_client(self) -> Groq:
        return Groq(api_key=self.api_key, timeout=self.timeout, max_retries=0)

    def generate_structured_answer(
        self,
        system_prompt: str,
        user_prompt: str,
    ) -> tuple[StructuredFinancialAnswer, str]:
        if not self.api_key:
            raise LLMProviderError("GROQ_API_KEY is not configured on the backend.", status_code=503)
        if not self.model:
            raise LLMProviderError("GROQ_MODEL is not configured on the backend.", status_code=503)

        client = self._build_client()
        last_error: Exception | None = None

        for attempt in range(self.max_retries + 1):
            try:
                response = client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=0.0,
                    max_completion_tokens=1200,
                    response_format={"type": "json_object"},
                )
                content = response.choices[0].message.content or ""
                parsed = _extract_json_object(content)
                validated = StructuredFinancialAnswer.model_validate(parsed)
                if validated.insufficient_evidence and not validated.answer.strip():
                    validated.answer = INSUFFICIENT_MSG
                return validated, self.model
            except RateLimitError as exc:
                last_error = exc
                logger.warning("Groq rate limit hit on attempt %s", attempt + 1)
                if attempt < self.max_retries:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                raise LLMProviderError(
                    "AI service rate limit exceeded. Please retry shortly.", status_code=429
                ) from exc
            except APITimeoutError as exc:
                last_error = exc
                logger.warning("Groq timeout on attempt %s", attempt + 1)
                if attempt < self.max_retries:
                    time.sleep(1.0)
                    continue
                raise LLMProviderError(
                    "AI service request timed out. Please retry.", status_code=504
                ) from exc
            except (json.JSONDecodeError, ValueError, ValidationError) as exc:
                last_error = exc
                logger.warning("Groq response validation failed on attempt %s: %s", attempt + 1, exc)
                if attempt < self.max_retries:
                    continue
                raise LLMProviderError(
                    "AI service returned an invalid structured response.", status_code=502
                ) from exc
            except APIConnectionError as exc:
                last_error = exc
                logger.warning("Groq connection error on attempt %s", attempt + 1)
                if attempt < self.max_retries:
                    time.sleep(1.0)
                    continue
                raise LLMProviderError(
                    "Unable to reach the AI service right now.", status_code=502
                ) from exc
            except APIError as exc:
                logger.error("Groq API error (status=%s)", getattr(exc, "status_code", "unknown"))
                raise LLMProviderError(
                    "AI service returned an error while generating the answer.", status_code=502
                ) from exc

        raise LLMProviderError(f"AI service failed: {type(last_error).__name__}", status_code=502)


def get_llm_provider() -> LLMProvider:
    return GroqProvider()

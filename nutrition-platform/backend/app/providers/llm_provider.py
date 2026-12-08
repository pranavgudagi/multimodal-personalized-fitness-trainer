import json
import logging
from typing import Any, Dict

import httpx

from app.config import settings
from app.providers.nutrition_provider import NutritionProvider
from app.providers.mock_provider import MockNutritionProvider

logger = logging.getLogger("nutrition.llm_provider")

_REQUIRED_MEAL_KEYS = {"meal", "reason", "protein", "carbohydrates", "fat", "calories"}

_SYSTEM_PROMPT = (
    "You are a sports nutrition assistant. Given a JSON workout/profile context, "
    "return ONLY a JSON array of exactly 3 meal objects, each with keys: "
    "meal, reason, protein, carbohydrates, fat, calories (all strings except meal/reason "
    "which are short text). No markdown, no prose outside the JSON array. "
    "Personalize meals to the user's diet_type, allergies, dislikes, goal, and this "
    "specific session (intensity, exercise, mistakes). The 'reason' field should briefly "
    "cite WHY this meal fits (e.g. 'high protein for post-biceps refuel', 'vegetarian, "
    "avoids your mushroom dislike'). Never give medical claims -- this is general fitness "
    "guidance only."
)


class LLMNutritionProvider(NutritionProvider):
    """
    Provider-agnostic HTTP client for LLM-backed meal generation.

    Configure via env:
      LLM_PROVIDER: openai | anthropic | gemini | groq | mock
      LLM_API_KEY:  provider API key
      LLM_MODEL:    e.g. "gemini-2.0-flash", "gpt-4o-mini", "llama-3.1-70b-versatile"

    If the call fails, times out, or returns invalid JSON, this falls back to
    MockNutritionProvider automatically -- the caller never sees an exception or
    a broken response.
    """

    def __init__(self):
        self._fallback = MockNutritionProvider()
        # Records what actually produced the meals returned by the most recent
        # generate_meals() call. Read by nutrition_service so the API response
        # honestly reports "llm" vs "llm_fallback" instead of always saying "llm".
        self.last_source: str = "llm"

    def generate_meals(self, context: Dict[str, Any]) -> list[dict]:
        if not settings.llm_api_key or settings.llm_provider in ("", "mock"):
            logger.info("LLM not configured -- using rule-based fallback.")
            self.last_source = "llm_fallback"
            return self._fallback.generate_meals(context)

        try:
            raw = self._call_llm(context)
            meals = self._parse_and_validate(raw)
            self.last_source = "llm"
            return meals
        except Exception as exc:  # noqa: BLE001 -- intentionally broad: any failure must fall back, never crash the request
            logger.warning("LLM provider failed (%s) -- falling back to rule-based meals.", exc)
            self.last_source = "llm_fallback"
            return self._fallback.generate_meals(context)

    # ---------------------------------------------------------------- dispatch
    def _call_llm(self, context: Dict[str, Any]) -> str:
        provider = (settings.llm_provider or "").lower()
        user_content = json.dumps(context)

        if provider == "gemini":
            return self._call_gemini(user_content)
        if provider == "anthropic":
            return self._call_anthropic(user_content)
        # openai, groq, or any OpenAI-compatible endpoint (e.g. together.ai, ollama)
        return self._call_openai_compatible(user_content)

    # -------------------------------------------------------- provider clients
    def _call_gemini(self, user_content: str) -> str:
        # Gemini uses ?key=<KEY> in URL (not a Bearer header) and a different body/response shape.
        model = settings.llm_model or "gemini-2.0-flash"
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent?key={settings.llm_api_key}"
        )
        body = {
            "system_instruction": {"parts": [{"text": _SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": user_content}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0.4,
            },
        }
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(url, json=body)
            resp.raise_for_status()
            data = resp.json()
            return data["candidates"][0]["content"]["parts"][0]["text"]

    def _call_anthropic(self, user_content: str) -> str:
        model = settings.llm_model or "claude-haiku-4-5"
        url = "https://api.anthropic.com/v1/messages"
        headers = {
            "x-api-key": settings.llm_api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        body = {
            "model": model,
            "max_tokens": 1024,
            "system": _SYSTEM_PROMPT,
            "messages": [{"role": "user", "content": user_content}],
        }
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(url, headers=headers, json=body)
            resp.raise_for_status()
            data = resp.json()
            return data["content"][0]["text"]

    def _call_openai_compatible(self, user_content: str) -> str:
        # Covers openai and groq (Groq exposes an OpenAI-compatible endpoint).
        provider = (settings.llm_provider or "").lower()
        if provider == "groq":
            url = "https://api.groq.com/openai/v1/chat/completions"
            model = settings.llm_model or "llama-3.1-70b-versatile"
        else:
            url = "https://api.openai.com/v1/chat/completions"
            model = settings.llm_model or "gpt-4o-mini"
        headers = {"Authorization": f"Bearer {settings.llm_api_key}"}
        body = {
            "model": model,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
        }
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(url, headers=headers, json=body)
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]

    # ------------------------------------------------------------- validation
    # Aliases LLMs commonly use for our canonical keys. Normalized on the way in
    # so the downstream schema stays clean without having to nag the prompt.
    _KEY_ALIASES = {
        "meal": ("meal", "name", "meal_name", "dish", "title"),
        "reason": ("reason", "why", "rationale", "explanation", "note"),
        "protein": ("protein", "protein_g", "protein_grams", "proteins"),
        "carbohydrates": ("carbohydrates", "carbs", "carb", "carbohydrate", "carbs_g", "carbohydrates_g"),
        "fat": ("fat", "fats", "fat_g", "fat_grams", "total_fat"),
        "calories": ("calories", "kcal", "energy", "calorie", "calories_kcal"),
    }

    def _normalize_meal(self, item: dict) -> dict | None:
        """Return a canonicalized meal dict, or None if a required field can't be filled."""
        # Case-insensitive lookup so "Protein" / "Carbs" / etc. still match.
        lower = {k.lower(): v for k, v in item.items()}
        out: dict = {}
        for canonical, aliases in self._KEY_ALIASES.items():
            value = None
            for a in aliases:
                if a in lower and lower[a] not in (None, ""):
                    value = lower[a]
                    break
            if value is None:
                return None
            # Numeric fields sometimes come back as ints/floats; stringify so the
            # response schema (which types these as strings) stays happy.
            if not isinstance(value, str):
                value = str(value)
            out[canonical] = value
        return out

    def _parse_and_validate(self, raw: str) -> list[dict]:
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            # Preview the raw text so we can see what the LLM actually returned.
            preview = raw[:400].replace("\n", " ")
            raise ValueError(f"LLM returned non-JSON text: {preview!r}") from exc

        # Some providers (OpenAI json_object mode, occasional Gemini output) wrap the
        # array in an object like {"meals": [...]}. Unwrap if so.
        if isinstance(parsed, dict):
            for key in ("meals", "recommendations", "data", "result"):
                if key in parsed and isinstance(parsed[key], list):
                    parsed = parsed[key]
                    break
        if not isinstance(parsed, list) or len(parsed) == 0:
            raise ValueError(f"LLM response was not a non-empty JSON array. Raw: {raw[:400]!r}")

        normalized: list[dict] = []
        for item in parsed:
            if not isinstance(item, dict):
                raise ValueError(f"LLM meal item was not a dict: {item!r}")
            norm = self._normalize_meal(item)
            if norm is None:
                raise ValueError(
                    f"LLM meal item missing required keys (got {sorted(item.keys())}, "
                    f"want one alias each for {list(self._KEY_ALIASES.keys())}). Raw item: {item!r}"
                )
            normalized.append(norm)
        return normalized


def get_nutrition_provider() -> NutritionProvider:
    if settings.llm_provider in ("", "mock"):
        return MockNutritionProvider()
    return LLMNutritionProvider()

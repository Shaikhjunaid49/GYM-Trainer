import os

from groq import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    AuthenticationError,
    Groq,
    GroqError,
    RateLimitError,
)
import streamlit as st

from services.config import PROMPT


class CoachError(Exception):
    """Friendly error raised when a Groq API call fails or returns empty text."""


def resolve_groq_api_key(secrets=None) -> str:
    """Resolve GROQ_API_KEY from environment variables (.env) first, then Streamlit secrets."""
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if api_key or secrets is None:
        return api_key

    try:
        # Check load_if_populated first so missing secrets.toml doesn't raise or log noise
        if hasattr(secrets, "load_if_populated") and not secrets.load_if_populated():
            return ""
        if "GROQ_API_KEY" in secrets:
            return str(secrets["GROQ_API_KEY"]).strip()
    except Exception:
        return ""
    return ""


@st.cache_resource
def get_groq_client(api_key: str) -> Groq:
    """Create and cache a single Groq client per API key."""
    return Groq(api_key=api_key)


class LLMCoach:
    """Generates brief real-time coaching cues using Groq chat completions."""

    def __init__(self, groq_client, model: str = "llama-3.3-70b-versatile"):
        self.client = groq_client
        self.model = model
        self.history = []
        self.system_prompt = PROMPT

    def reset(self) -> None:
        self.history.clear()

    def give_feedback(self, event: str, issue: str | None = None) -> str:
        prompt = f"Event: {event}"
        if issue:
            prompt += f" | Form Issue: {issue}"

        messages = [
            {"role": "system", "content": self.system_prompt},
            *self.history,
            {"role": "user", "content": prompt},
        ]

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.4,
            )
        except AuthenticationError as exc:
            raise CoachError(
                "Invalid Groq API key. Using static coaching messages instead."
            ) from exc
        except RateLimitError as exc:
            raise CoachError(
                "Groq rate limit reached. Temporarily using static coaching messages."
            ) from exc
        except (APIConnectionError, APITimeoutError) as exc:
            raise CoachError(
                "Could not reach Groq API. Using static coaching messages instead."
            ) from exc
        except (APIError, GroqError) as exc:
            raise CoachError(
                "Groq API error occurred. Using static coaching messages instead."
            ) from exc
        except Exception as exc:
            raise CoachError(
                "AI Coach encountered an error. Using static coaching messages."
            ) from exc

        choices = getattr(response, "choices", None) or []
        text = (choices[0].message.content or "").strip() if choices else ""
        if not text:
            raise CoachError(
                "Groq returned an empty response. Using static coaching messages."
            )

        self.history.append({"role": "user", "content": prompt})
        self.history.append({"role": "assistant", "content": text})
        # Cap stored history to the last 5 user/assistant turns so memory stays bounded
        self.history = self.history[-10:]

        return text
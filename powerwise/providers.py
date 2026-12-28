"""Choose the live model service from the environment or the project's .env file."""

import os
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


def setting(name):
    """The process environment wins over .env. Blank values count as unset."""
    from dotenv import dotenv_values

    return os.getenv(name) or dotenv_values(ENV_FILE).get(name) or None


@dataclass(frozen=True)
class Provider:
    name: str
    title: str
    key_name: str
    base_url: str
    model: str
    max_tokens: int = 100
    per_minute: int = 0  # Zero disables pacing and rate-limit retries.
    extra: dict = field(default_factory=dict)

    @property
    def label(self):
        return f"{self.model.split('/')[-1]} via {self.title}"


PROVIDERS = {
    p.name: p
    for p in (
        # Reasoning tokens count toward the completion limit, so it exceeds the visible reply.
        Provider(
            "groq",
            "Groq",
            "GROQ_API_KEY",
            "https://api.groq.com/openai/v1",
            "openai/gpt-oss-20b",
            max_tokens=512,
            per_minute=9,
            extra={"reasoning_effort": "low"},
        ),
        Provider(
            "gemini",
            "Gemini",
            "GEMINI_API_KEY",
            "https://generativelanguage.googleapis.com/v1beta/openai/",
            "gemini-3.5-flash-lite",
            max_tokens=512,
            per_minute=9,
        ),
        Provider(
            "openai",
            "OpenAI",
            "OPENAI_API_KEY",
            "https://api.openai.com/v1",
            "gpt-4o-mini",
        ),
    )
}


def live_provider():
    """POWERWISE_PROVIDER if set, otherwise the first service that has a key."""
    from dataclasses import replace

    name = setting("POWERWISE_PROVIDER")
    if name:
        if name.lower() not in PROVIDERS:
            raise ValueError("POWERWISE_PROVIDER must be groq, gemini or openai.")
        chosen = PROVIDERS[name.lower()]
    else:
        chosen = next(
            (p for p in PROVIDERS.values() if setting(p.key_name)), PROVIDERS["groq"]
        )
    model = setting("POWERWISE_MODEL")
    return replace(chosen, model=model) if model else chosen


def live_allowed():
    return setting("POWERWISE_ALLOW_PAID") == "1"


_sent = {}


def wait_for_slot(provider):
    """Allow bursts, but keep requests in any rolling minute below the free limit."""
    if not provider.per_minute:
        return
    sent = _sent.setdefault(provider.name, deque())
    if len(sent) >= provider.per_minute:
        time.sleep(max(0, 61 - (time.monotonic() - sent[0])))
        sent.popleft()
    sent.append(time.monotonic())


def complete(client, provider, **request):
    """One completion. A rate-limited request, which produced no reply, is retried once."""
    import openai

    for attempt in range(2):
        wait_for_slot(provider)
        try:
            return client.chat.completions.create(
                model=provider.model,
                max_completion_tokens=provider.max_tokens,
                **provider.extra,
                **request,
            )
        except openai.RateLimitError as exc:
            try:
                delay = float(exc.response.headers.get("retry-after", ""))
            except ValueError:
                delay = 20
            if attempt or not provider.per_minute or delay > 60:
                raise ValueError(
                    f"{provider.title} rate limit or quota reached. Try again later or use a recorded run."
                ) from exc
            time.sleep(delay)
        except (openai.AuthenticationError, openai.PermissionDeniedError) as exc:
            raise ValueError(
                f"{provider.title} rejected the API key. Check {provider.key_name} in .env."
            ) from exc
        except openai.APIConnectionError as exc:
            raise ValueError(
                f"Could not reach {provider.title}. Check the internet connection."
            ) from exc
        except openai.APIStatusError as exc:
            # The service rejected its own malformed reply. A second try usually works.
            malformed = "json_validate_failed" in str(exc.body)
            if malformed and provider.per_minute and not attempt:
                continue
            raise ValueError(
                f"{provider.title} could not complete the request (HTTP {exc.status_code}, model {provider.model})."
            ) from exc

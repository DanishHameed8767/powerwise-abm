"""Keep tests away from the developer's real keys and live settings."""

import pytest
from powerwise import providers


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch, tmp_path):
    monkeypatch.setattr(providers, "ENV_FILE", tmp_path / "missing.env")
    monkeypatch.setattr(providers, "_sent", {})
    for name in (
        "GROQ_API_KEY",
        "GEMINI_API_KEY",
        "OPENAI_API_KEY",
        "POWERWISE_PROVIDER",
        "POWERWISE_MODEL",
        "POWERWISE_ALLOW_PAID",
    ):
        monkeypatch.delenv(name, raising=False)

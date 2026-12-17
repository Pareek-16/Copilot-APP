"""Environment-driven LLM Client supporting NVIDIA NIM (primary) and Groq (optional alternative)."""

from __future__ import annotations

from typing import Any

from langchain_openai import ChatOpenAI

from app.core.config import Settings, get_settings


def get_llm_client(
    preferred_provider: str = "auto",
    settings: Settings | None = None,
    temperature: float = 0.2,
) -> tuple[ChatOpenAI | None, str]:
    """Return (ChatOpenAI client or None, provider_label).

    Never fabricates a connection when API keys are absent; returns None with 'deterministic_fallback'.
    """
    cfg = settings or get_settings()
    pref = preferred_provider if preferred_provider in {"auto", "nvidia", "groq"} else cfg.llm_provider

    use_nvidia = False
    use_groq = False
    if pref == "nvidia" and cfg.nvidia_api_key.strip():
        use_nvidia = True
    elif pref == "groq" and cfg.groq_api_key.strip():
        use_groq = True
    elif pref == "auto":
        if cfg.nvidia_api_key.strip():
            use_nvidia = True
        elif cfg.groq_api_key.strip():
            use_groq = True

    if use_nvidia:
        client = ChatOpenAI(
            api_key=cfg.nvidia_api_key,
            base_url=cfg.nvidia_base_url,
            model=cfg.nvidia_model,
            temperature=temperature,
            timeout=25,
        )
        return client, f"nvidia_nim:{cfg.nvidia_model}"

    if use_groq:
        client = ChatOpenAI(
            api_key=cfg.groq_api_key,
            base_url=cfg.groq_base_url,
            model=cfg.groq_model,
            temperature=temperature,
            timeout=25,
        )
        return client, f"groq:{cfg.groq_model}"

    return None, "deterministic_fallback"


def invoke_llm_reasoning(
    system_prompt: str,
    user_prompt: str,
    preferred_provider: str = "auto",
) -> tuple[str | None, str]:
    """Call the configured LLM provider for reasoning over verified backend facts."""
    client, label = get_llm_client(preferred_provider=preferred_provider)
    if client is None:
        return None, label
    try:
        msg = client.invoke(
            [
                ("system", system_prompt),
                ("human", user_prompt),
            ]
        )
        content = getattr(msg, "content", "")
        if isinstance(content, list):
            content = " ".join(str(part) for part in content)
        return str(content).strip(), label
    except Exception:
        return None, "deterministic_fallback_after_error"

"""Thin wrapper around the Anthropic SDK: PDF in, validated Pydantic object out."""
import base64
from typing import Optional, Type, TypeVar

import anthropic
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)

_client: Optional[anthropic.Anthropic] = None


def client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
    return _client


class ClaudeRefused(RuntimeError):
    pass


def ask(
    *,
    model: str,
    effort: str,
    system: str,
    prompt: str,
    output: Type[T],
    pdf: Optional[bytes] = None,
    max_tokens: int = 16000,
) -> T:
    content = []
    if pdf is not None:
        content.append({
            "type": "document",
            "source": {
                "type": "base64",
                "media_type": "application/pdf",
                "data": base64.standard_b64encode(pdf).decode("ascii"),
            },
        })
    content.append({"type": "text", "text": prompt})

    response = client().beta.messages.parse(
        model=model,
        max_tokens=max_tokens,
        system=system,
        thinking={"type": "adaptive"},
        output_config={"effort": effort},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        messages=[{"role": "user", "content": content}],
        output_format=output,
    )
    if response.stop_reason == "refusal":
        raise ClaudeRefused(str(getattr(response, "stop_details", "")))
    if response.stop_reason == "max_tokens":
        raise RuntimeError("Claude hit max_tokens; raise the limit")
    if response.parsed_output is None:
        raise RuntimeError("Claude returned no parsable output")
    return response.parsed_output

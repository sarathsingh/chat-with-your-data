"""Settings come from environment variables or a private .env file."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# US dollars per million tokens: (input, output). OpenAI list prices, December 2026.
PRICES = {
    "gpt-6-luna": (0.10, 0.50),
}


@dataclass(frozen=True)
class Settings:
    base_url: str | None
    api_key: str
    model: str


def load_settings() -> Settings:
    load_dotenv(Path.cwd() / ".env")
    load_dotenv(Path.home() / ".ai-portfolio" / ".env")
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not set. Copy .env.example to .env and fill it in.")
    return Settings(
        base_url=os.getenv("OPENAI_BASE_URL") or None,
        api_key=api_key,
        model=os.getenv("MODEL_FAST", "gpt-6-luna"),
    )


def cost_usd(model: str, input_tokens: int, output_tokens: int = 0) -> float:
    price_in, price_out = PRICES.get(model, (0.0, 0.0))
    return (input_tokens * price_in + output_tokens * price_out) / 1_000_000

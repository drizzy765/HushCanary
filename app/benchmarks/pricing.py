"""Model cost calculation from recorded token counts.

Offline model runs cost zero. Groq cost is computed only when the price table
is supplied via environment (USD per million tokens); otherwise the cost is
unknown (None) rather than guessed.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation

from app import config


def model_cost_usd(model: str | None, input_tokens: int, output_tokens: int) -> str | None:
    if not model or model == "offline":
        return "0"
    if model.startswith("groq:"):
        raw_in = config.groq_input_usd_per_mtok()
        raw_out = config.groq_output_usd_per_mtok()
        if not raw_in or not raw_out:
            return None
        try:
            price_in = Decimal(raw_in)
            price_out = Decimal(raw_out)
        except InvalidOperation:
            return None
        if price_in < 0 or price_out < 0:
            return None
        cost = (Decimal(max(input_tokens, 0)) / Decimal(1_000_000)) * price_in
        cost += (Decimal(max(output_tokens, 0)) / Decimal(1_000_000)) * price_out
        return "0" if cost == 0 else format(cost.normalize(), "f")
    return None

"""Field types that give every timestamp and price the exact form of the contract."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Annotated, Any

from pydantic import AwareDatetime, BeforeValidator, PlainSerializer

from app.core.text import ascii_digits

_CENT = Decimal("0.01")


def ts(moment: datetime) -> str:
    """UTC, whole seconds, with a Z."""
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def money(value: Decimal) -> str:
    return f"{value:.2f}"


def _read_money(value: Any) -> Any:
    if isinstance(value, bool) or not isinstance(value, str | int | float | Decimal):
        raise ValueError("must be an amount of money")
    try:
        amount = Decimal(ascii_digits(str(value)).strip())
        if not amount.is_finite() or amount < 0 or amount >= Decimal(10) ** 10:
            raise ValueError("amount is out of range")
        rounded = amount.quantize(_CENT, ROUND_HALF_UP)
    except InvalidOperation:
        raise ValueError("must be an amount of money") from None
    if rounded != amount:
        raise ValueError("at most two decimals")
    return rounded


Ts = Annotated[datetime, PlainSerializer(ts, return_type=str)]
TsIn = AwareDatetime
Money = Annotated[Decimal, PlainSerializer(money, return_type=str)]
MoneyIn = Annotated[Decimal, BeforeValidator(_read_money)]
Digits = Annotated[
    str, BeforeValidator(lambda v: ascii_digits(v).strip() if isinstance(v, str) else v)
]

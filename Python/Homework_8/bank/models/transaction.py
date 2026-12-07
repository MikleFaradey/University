"""Immutable accounting events."""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True)
class Transaction:
    occurred_at: datetime
    kind: str
    amount: Decimal
    balance_after: Decimal
    status: str = "success"
    reference: str | None = None

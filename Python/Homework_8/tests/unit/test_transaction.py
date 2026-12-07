from datetime import datetime
from decimal import Decimal
from dataclasses import FrozenInstanceError
import pytest
from bank.models.transaction import Transaction


def test_transaction_is_immutable():
    tx = Transaction(datetime(2026, 12, 3), "deposit", Decimal("12.00"), Decimal("20.00"))
    assert tx.status == "success"
    with pytest.raises(FrozenInstanceError):
        tx.amount = Decimal("999")

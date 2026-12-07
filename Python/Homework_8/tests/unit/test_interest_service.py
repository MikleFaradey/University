from datetime import datetime
from decimal import Decimal
import pytest
from bank.exceptions import AccountFrozenError
from bank.models.account import DebitAccount, SavingsAccount
from bank.services.interest_service import InterestService


def test_monthly_interest_and_next_month(clock):
    acc = SavingsAccount("s", "u", interest_rate="0.12", clock=clock)
    acc.deposit("1200")
    service = InterestService(clock=clock)
    assert service.accrue(acc) == Decimal("12.00")
    assert acc.balance == Decimal("1212.00")
    assert service.accrue(acc) == 0  # must not accrue twice in same month
    clock.set(datetime(2027, 1, 1))
    assert service.accrue(acc) == Decimal("12.12")


def test_not_savings(clock):
    with pytest.raises(TypeError, match="только на накопительный счёт"):
        InterestService(clock=clock).accrue(DebitAccount("d", "u"))


def test_frozen_savings(clock):
    acc = SavingsAccount("s", "u", clock=clock)
    acc.is_frozen = True
    with pytest.raises(AccountFrozenError, match="Счёт заблокирован"):
        InterestService(clock=clock).accrue(acc)


def test_zero_interest_marks_month(clock):
    acc = SavingsAccount("s", "u", clock=clock)
    assert InterestService(clock=clock).accrue(acc) == 0
    assert acc.get_history() == ()

from datetime import datetime
from decimal import Decimal
import pytest
from bank.exceptions import AccountFrozenError, InsufficientFundsError, InvalidAmountError, WithdrawalLimitError
from bank.models.account import CreditAccount, DebitAccount, SavingsAccount, as_money


@pytest.mark.parametrize("bad", [0, -1, "NaN", "Infinity", "abc", None, "1.001"])
def test_invalid_amount(bad):
    with pytest.raises(InvalidAmountError, match="Некорректная сумма"):
        as_money(bad)


def test_debit_operations_and_history(clock):
    acc = DebitAccount("d", "user", clock=clock)
    acc.deposit(Decimal("100.50"))
    acc.withdraw("0.50")
    assert acc.balance == Decimal("100.00")
    assert [t.kind for t in acc.get_history()] == ["deposit", "withdrawal"]
    assert acc.get_history()[0].status == "success"
    with pytest.raises(InsufficientFundsError, match="Недостаточно средств"):
        acc.withdraw("100.01")
    assert len(acc.get_history()) == 2


def test_frozen_account_rejects_all_transactions(clock):
    acc = DebitAccount("d", "u", clock=clock)
    acc.is_frozen = True
    with pytest.raises(AccountFrozenError, match="Счёт заблокирован"):
        acc.deposit(1)
    with pytest.raises(AccountFrozenError, match="Счёт заблокирован"):
        acc.withdraw(1)


@pytest.mark.parametrize("value,expected_ok", [("100.00", True), ("100.01", False)])
def test_debit_boundary(value, expected_ok, clock):
    acc = DebitAccount("d", "u", clock=clock)
    acc.deposit("100")
    if expected_ok:
        acc.withdraw(value)
        assert acc.balance == 0
    else:
        with pytest.raises(InsufficientFundsError, match="Недостаточно средств"):
            acc.withdraw(value)


@pytest.mark.parametrize("amount,ok", [("300.00", True), ("300.01", False)])
def test_credit_limit_boundary(amount, ok, clock):
    acc = CreditAccount("cred", "u", credit_limit="300.00", clock=clock)
    if ok:
        acc.withdraw(amount)
        assert acc.balance == Decimal("-300.00")
    else:
        with pytest.raises(InsufficientFundsError, match="Недостаточно средств"):
            acc.withdraw(amount)


def test_credit_invalid_limit(clock):
    with pytest.raises(ValueError, match="Кредитный лимит"):
        CreditAccount("c", "u", credit_limit=0, clock=clock)


def test_savings_limit_resets_on_month_boundary(clock):
    acc = SavingsAccount("s", "u", clock=clock)
    acc.deposit("100")
    for _ in range(3):
        acc.withdraw("10")
    with pytest.raises(WithdrawalLimitError, match="Превышен лимит снятий"):
        acc.withdraw("1")
    clock.set(datetime(2027, 1, 1))
    acc.withdraw("1")
    assert acc.balance == Decimal("69")


def test_savings_invalid_rate(clock):
    with pytest.raises(ValueError, match="Процентная ставка"):
        SavingsAccount("s", "u", interest_rate="1.5", clock=clock)

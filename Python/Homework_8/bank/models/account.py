"""Debit, savings, and credit accounts. All money is Decimal."""
from datetime import datetime
from decimal import Decimal, InvalidOperation

from bank.exceptions import (
    AccountFrozenError, InsufficientFundsError, InvalidAmountError, WithdrawalLimitError,
)
from bank.models.transaction import Transaction


def as_money(value) -> Decimal:
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as error:
        raise InvalidAmountError(value) from error
    if not number.is_finite() or number <= 0 or number.as_tuple().exponent < -2:
        raise InvalidAmountError(value)
    return number


class Account:
    def __init__(self, account_id: str, owner_id: str, currency: str = "RUB", clock=None):
        self.account_id = account_id
        self.owner_id = owner_id
        self.currency = currency.upper()
        self._balance = Decimal("0.00")
        self.is_frozen = False
        self._history: list[Transaction] = []
        self.clock = clock or datetime.now

    @property
    def balance(self) -> Decimal:
        return self._balance

    def _active(self):
        if self.is_frozen:
            raise AccountFrozenError(self.account_id)

    def _record(self, kind: str, amount: Decimal, reference: str | None = None):
        self._history.append(Transaction(self.clock(), kind, amount, self._balance, reference=reference))

    def deposit(self, amount, reference: str | None = None):
        self._active()
        amount = as_money(amount)
        self._balance += amount
        self._record("deposit", amount, reference)

    def withdraw(self, amount, reference: str | None = None):
        self._active()
        amount = as_money(amount)
        if amount > self._balance:
            raise InsufficientFundsError()
        self._balance -= amount
        self._record("withdrawal", amount, reference)

    def get_history(self) -> tuple[Transaction, ...]:
        return tuple(self._history)

    def _snapshot(self):
        return self._balance, list(self._history)

    def _restore(self, snapshot):
        self._balance, self._history = snapshot[0], list(snapshot[1])


class DebitAccount(Account):
    pass


class SavingsAccount(Account):
    def __init__(self, *args, interest_rate="0.05", **kwargs):
        super().__init__(*args, **kwargs)
        self.interest_rate = Decimal(str(interest_rate))
        if self.interest_rate < 0 or self.interest_rate > 1:
            raise ValueError("Процентная ставка должна быть от 0 до 1")
        self._withdrawals: dict[tuple[int, int], int] = {}
        self._last_interest_month: tuple[int, int] | None = None

    def withdraw(self, amount, reference=None):
        self._active()
        amount = as_money(amount)
        now = self.clock()
        key = (now.year, now.month)
        if self._withdrawals.get(key, 0) >= 3:
            raise WithdrawalLimitError()
        super().withdraw(amount, reference)
        self._withdrawals[key] = self._withdrawals.get(key, 0) + 1

    def _snapshot(self):
        return super()._snapshot(), dict(self._withdrawals), self._last_interest_month

    def _restore(self, snapshot):
        super()._restore(snapshot[0])
        self._withdrawals = dict(snapshot[1])
        self._last_interest_month = snapshot[2]


class CreditAccount(Account):
    def __init__(self, *args, credit_limit="10000.00", **kwargs):
        super().__init__(*args, **kwargs)
        self.credit_limit = Decimal(str(credit_limit))
        if self.credit_limit <= 0:
            raise ValueError("Кредитный лимит должен быть положительным")

    def withdraw(self, amount, reference=None):
        self._active()
        amount = as_money(amount)
        if self._balance - amount < -self.credit_limit:
            raise InsufficientFundsError()
        self._balance -= amount
        self._record("withdrawal", amount, reference)

"""Monthly savings interest with dependency-injected time."""
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from bank.models.account import SavingsAccount


class InterestService:
    def __init__(self, clock=None):
        self.clock = clock or datetime.now

    def accrue(self, account: SavingsAccount):
        if not isinstance(account, SavingsAccount):
            raise TypeError("Проценты начисляются только на накопительный счёт")
        account._active()
        now = self.clock()
        key = (now.year, now.month)
        if account._last_interest_month == key:
            return Decimal("0.00")
        interest = (account.balance * account.interest_rate / 12).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        if interest > 0:
            account.deposit(interest, reference="monthly-interest")
        account._last_interest_month = key
        return interest

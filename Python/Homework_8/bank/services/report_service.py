"""Account statements and consolidated balances with currency conversion."""
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP


class ReportService:
    def __init__(self, repo, currency_api):
        self.repo = repo
        self.currency_api = currency_api

    def statement(self, account_id, start: datetime, end: datetime):
        if start > end:
            raise ValueError("Начало периода позже окончания")
        account = self.repo.get_account(account_id)
        return tuple(tx for tx in account.get_history() if start <= tx.occurred_at <= end)

    def total_balance(self, customer_id, currency="RUB"):
        customer = self.repo.get_customer(customer_id)
        target = currency.upper()
        total = Decimal("0.00")
        for account_id in customer.account_ids:
            account = self.repo.get_account(account_id)
            if account.currency == target:
                total += account.balance
            else:
                rate = Decimal(str(self.currency_api.get_rate(account.currency, target)))
                if not rate.is_finite() or rate <= 0:
                    raise ValueError("Некорректный валютный курс")
                total += account.balance * rate
        return total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

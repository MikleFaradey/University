"""Transfer coordinator with atomic rollback under a repository lock."""
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP

from bank.exceptions import DailyLimitExceededError, InvalidAmountError
from bank.models.account import as_money


class TransferService:
    def __init__(self, repo, currency_api, clock=None, daily_limit="100000.00"):
        self.repo = repo
        self.currency_api = currency_api
        self.clock = clock or datetime.now
        self.daily_limit = Decimal(str(daily_limit))
        self._daily_usage: dict[tuple[str, str, object], Decimal] = {}

    def transfer(self, source_id, target_id, amount):
        with self.repo.lock:
            source = self.repo.get_account(source_id)
            target = self.repo.get_account(target_id)
            amount = as_money(amount)
            if source_id == target_id:
                raise InvalidAmountError("перевод самому себе")
            now = self.clock()
            # Per-client, per-currency limit: no external FX needed for same-currency transfers.
            key = (source.owner_id, source.currency, now.date())
            used = self._daily_usage.get(key, Decimal("0"))
            if used + amount > self.daily_limit:
                raise DailyLimitExceededError()
            target_amount = amount
            if source.currency != target.currency:
                rate = Decimal(str(self.currency_api.get_rate(source.currency, target.currency)))
                if not rate.is_finite() or rate <= 0:
                    raise InvalidAmountError(rate)
                target_amount = (amount * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                target_amount = as_money(target_amount)
            # Capture full observable account state, including history/monthly counters.
            old_source, old_target = source._snapshot(), target._snapshot()
            try:
                source.withdraw(amount, reference=f"to:{target_id}")
                target.deposit(target_amount, reference=f"from:{source_id}")
            except Exception:
                source._restore(old_source)
                target._restore(old_target)
                raise
            self._daily_usage[key] = used + amount
            return target_amount

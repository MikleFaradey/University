"""Account lifecycle: open, close, freeze and unfreeze."""
from bank.models.account import DebitAccount, SavingsAccount, CreditAccount


class AccountService:
    ACCOUNT_TYPES = {"debit": DebitAccount, "savings": SavingsAccount, "credit": CreditAccount}

    def __init__(self, repo, clock=None):
        self.repo = repo
        self.clock = clock

    def open(self, account_id, owner_id, kind="debit", currency="RUB", **kwargs):
        self.repo.get_customer(owner_id)
        if kind not in self.ACCOUNT_TYPES:
            raise ValueError("Неизвестный тип счёта")
        account = self.ACCOUNT_TYPES[kind](account_id, owner_id, currency, clock=self.clock, **kwargs)
        self.repo.add_account(account)
        return account

    def close(self, account_id):
        account = self.repo.get_account(account_id)
        if account.balance != 0:
            raise ValueError("Нельзя закрыть счёт с ненулевым балансом")
        self.repo.remove_account(account_id)

    def freeze(self, account_id):
        self.repo.get_account(account_id).is_frozen = True

    def unfreeze(self, account_id):
        self.repo.get_account(account_id).is_frozen = False

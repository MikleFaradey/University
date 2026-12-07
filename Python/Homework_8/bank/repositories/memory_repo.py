"""Explicit in-memory repository, easily isolated in each test."""
from threading import RLock

from bank.exceptions import AccountNotFoundError


class MemoryRepository:
    def __init__(self):
        self.customers = {}
        self.accounts = {}
        self.lock = RLock()

    def add_customer(self, customer):
        if customer.customer_id in self.customers:
            raise ValueError("Клиент уже существует")
        self.customers[customer.customer_id] = customer

    def get_customer(self, customer_id):
        try:
            return self.customers[customer_id]
        except KeyError as error:
            raise KeyError(f"Клиент не найден: {customer_id}") from error

    def add_account(self, account):
        if account.account_id in self.accounts:
            raise ValueError("Счёт уже существует")
        if account.owner_id not in self.customers:
            raise KeyError("Клиент не найден")
        self.accounts[account.account_id] = account
        self.customers[account.owner_id].account_ids.append(account.account_id)

    def get_account(self, account_id):
        try:
            return self.accounts[account_id]
        except KeyError as error:
            raise AccountNotFoundError(account_id) from error

    def remove_account(self, account_id):
        account = self.get_account(account_id)
        self.customers[account.owner_id].account_ids.remove(account_id)
        del self.accounts[account_id]

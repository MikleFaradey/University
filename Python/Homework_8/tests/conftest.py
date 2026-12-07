"""Reusable independent fixtures with explicit scope justification in README."""
from datetime import datetime
from decimal import Decimal
from unittest.mock import Mock

import pytest
from bank.external.currency_api import CurrencyAPI
from bank.models.customer import Customer
from bank.repositories.memory_repo import MemoryRepository
from bank.services.account_service import AccountService


class Clock:
    def __init__(self, value=None):
        self.value = value or datetime(2026, 12, 3, 10, 0)

    def __call__(self):
        return self.value

    def set(self, value):
        self.value = value


@pytest.fixture(scope="module")
def initial_date():
    """Immutable date is safe to share across a whole test module."""
    return datetime(2026, 12, 3, 10, 0)


@pytest.fixture
def clock(initial_date):
    """Mutable clock must not leak between tests: scope=function."""
    return Clock(initial_date)


@pytest.fixture
def repo():
    return MemoryRepository()


@pytest.fixture
def customer_two(repo, clock):
    customer = Customer("c1", "Иван Иванов", "ivan@example.org")
    repo.add_customer(customer)
    service = AccountService(repo, clock=clock)
    debit = service.open("a1", "c1", "debit")
    savings = service.open("a2", "c1", "savings", interest_rate="0.12")
    return customer, debit, savings


@pytest.fixture
def funded_account(customer_two):
    account = customer_two[1]
    account.deposit(Decimal("1000.00"))
    return account


@pytest.fixture
def exchange_stub():
    stub = Mock(spec=CurrencyAPI)
    rates = {("RUB", "USD"): Decimal("0.01"), ("USD", "RUB"): Decimal("100")}
    stub.get_rate.side_effect = lambda a, b: rates[(a, b)]
    return stub

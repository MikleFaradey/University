"""End-to-end domain workflow with only a stub for the external FX API."""
from datetime import datetime
from decimal import Decimal
import pytest
from bank.models.customer import Customer
from bank.services.account_service import AccountService
from bank.services.transfer_service import TransferService
from bank.services.interest_service import InterestService
from bank.services.report_service import ReportService


@pytest.mark.integration
def test_three_account_lifecycle(repo, clock, exchange_stub):
    repo.add_customer(Customer("alice", "Алиса Клиент", "alice@example.org"))
    accounts = AccountService(repo, clock=clock)
    debit = accounts.open("debit", "alice", "debit")
    savings = accounts.open("savings", "alice", "savings", interest_rate="0.12")
    credit = accounts.open("credit", "alice", "credit", credit_limit="500")
    debit.deposit("1000")
    credit.withdraw("100")
    transfers = TransferService(repo, exchange_stub, clock=clock)
    transfers.transfer("debit", "savings", "400")
    assert InterestService(clock=clock).accrue(savings) == Decimal("4.00")
    report = ReportService(repo, exchange_stub)
    assert (debit.balance, savings.balance, credit.balance) == (
        Decimal("600"), Decimal("404"), Decimal("-100")
    )
    assert report.total_balance("alice", "RUB") == Decimal("904.00")
    statement = report.statement("savings", datetime(2026, 12, 1), datetime(2026, 12, 31))
    assert [t.kind for t in statement] == ["deposit", "deposit"]
    assert statement[-1].reference == "monthly-interest"
    assert len(repo.get_customer("alice").account_ids) == 3


@pytest.mark.integration
def test_between_two_owners(repo, clock, exchange_stub):
    repo.add_customer(Customer("a", "Первый", "first@example.org"))
    repo.add_customer(Customer("b", "Второй", "second@example.org"))
    accounts = AccountService(repo, clock=clock)
    source = accounts.open("one", "a")
    target = accounts.open("two", "b")
    source.deposit(500)
    TransferService(repo, exchange_stub, clock=clock).transfer("one", "two", 125)
    assert (source.balance, target.balance) == (375, 125)

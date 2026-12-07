from datetime import datetime, timedelta
from decimal import Decimal
import pytest
from bank.services.account_service import AccountService
from bank.services.report_service import ReportService


def test_statement_period_and_invalid_dates(repo, customer_two, clock, exchange_stub):
    acc = customer_two[1]
    acc.deposit("10")
    clock.set(datetime(2026, 12, 5))
    acc.withdraw("5")
    report = ReportService(repo, exchange_stub)
    transactions = report.statement("a1", datetime(2026, 12, 4), datetime(2026, 12, 6))
    assert len(transactions) == 1
    assert transactions[0].kind == "withdrawal"
    with pytest.raises(ValueError, match="Начало периода"):
        report.statement("a1", datetime(2026, 12, 6), datetime(2026, 12, 4))


def test_total_balance_conversion(repo, customer_two, clock, exchange_stub):
    customer_two[1].deposit("100")
    dollar = AccountService(repo, clock=clock).open("usd", "c1", currency="USD")
    dollar.deposit("2")
    exchange_stub.get_rate.side_effect = None
    exchange_stub.get_rate.return_value = Decimal("100")
    report = ReportService(repo, exchange_stub)
    assert report.total_balance("c1", "RUB") == Decimal("300.00")
    exchange_stub.get_rate.assert_called_once_with("USD", "RUB")


def test_total_balance_same_currency_skips_fx(repo, customer_two, exchange_stub):
    customer_two[1].deposit("50")
    assert ReportService(repo, exchange_stub).total_balance("c1") == 50
    exchange_stub.get_rate.assert_not_called()


def test_invalid_fx_rate_report(repo, customer_two, clock, exchange_stub):
    AccountService(repo, clock=clock).open("usd", "c1", currency="USD")
    exchange_stub.get_rate.side_effect = None
    exchange_stub.get_rate.return_value = 0
    with pytest.raises(ValueError, match="Некорректный валютный курс"):
        ReportService(repo, exchange_stub).total_balance("c1", "RUB")

from datetime import datetime, timedelta
from decimal import Decimal
from unittest.mock import Mock, patch
import pytest
from bank.exceptions import CurrencyServiceError, DailyLimitExceededError, InsufficientFundsError, InvalidAmountError, AccountFrozenError
from bank.models.account import DebitAccount
from bank.models.customer import Customer
from bank.services.account_service import AccountService
from bank.services.transfer_service import TransferService


def test_same_currency_does_not_call_fx(repo, customer_two, exchange_stub, clock):
    _, source, target = customer_two
    source.deposit(100)
    service = TransferService(repo, exchange_stub, clock=clock)
    assert service.transfer("a1", "a2", "25.00") == Decimal("25.00")
    assert (source.balance, target.balance) == (Decimal("75"), Decimal("25"))
    exchange_stub.get_rate.assert_not_called()


def test_cross_currency_conversion(repo, customer_two, exchange_stub, clock):
    source = customer_two[1]
    source.deposit("500")
    other = AccountService(repo, clock=clock).open("us", "c1", currency="USD")
    exchange_stub.get_rate.side_effect = None
    exchange_stub.get_rate.return_value = Decimal("0.01")
    service = TransferService(repo, exchange_stub, clock=clock)
    assert service.transfer("a1", "us", "200") == Decimal("2.00")
    assert other.balance == Decimal("2.00")
    exchange_stub.get_rate.assert_called_once_with("RUB", "USD")


def test_fx_failure_preserves_both_balances(repo, customer_two, exchange_stub, clock):
    source = customer_two[1]
    source.deposit("500")
    target = AccountService(repo, clock=clock).open("us", "c1", currency="USD")
    exchange_stub.get_rate.side_effect = CurrencyServiceError("Сервис валют недоступен")
    service = TransferService(repo, exchange_stub, clock=clock)
    with pytest.raises(CurrencyServiceError, match="Сервис валют недоступен"):
        service.transfer("a1", "us", "200")
    assert (source.balance, target.balance) == (Decimal("500"), Decimal("0"))


def test_atomicity_rollback_includes_history(repo, customer_two, exchange_stub, clock):
    source = customer_two[1]
    target = customer_two[2]
    source.deposit("100")
    count_before = len(source.get_history())
    service = TransferService(repo, exchange_stub, clock=clock)
    with patch.object(target, "deposit", side_effect=RuntimeError("сбой зачисления")):
        with pytest.raises(RuntimeError, match="сбой зачисления"):
            service.transfer("a1", "a2", 40)
    assert source.balance == Decimal("100")
    assert target.balance == 0
    assert len(source.get_history()) == count_before
    assert not target.get_history()
    # A rejected transfer must not consume daily limit.
    assert service.transfer("a1", "a2", 40) == 40


def test_daily_limit_and_day_reset(repo, customer_two, exchange_stub, clock):
    source, target = customer_two[1:]
    source.deposit("1000")
    service = TransferService(repo, exchange_stub, clock=clock, daily_limit="100")
    service.transfer("a1", "a2", "100")
    with pytest.raises(DailyLimitExceededError, match="Превышен дневной лимит"):
        service.transfer("a1", "a2", "0.01")
    clock.set(datetime(2026, 12, 4))
    service.transfer("a1", "a2", "10")


def test_insufficient_funds_atomicity(repo, customer_two, exchange_stub, clock):
    service = TransferService(repo, exchange_stub, clock=clock)
    with pytest.raises(InsufficientFundsError, match="Недостаточно средств"):
        service.transfer("a1", "a2", 1)
    assert customer_two[2].balance == 0


def test_frozen_target_rolls_back(repo, customer_two, exchange_stub, clock):
    source, target = customer_two[1:]
    source.deposit(100)
    target.is_frozen = True
    service = TransferService(repo, exchange_stub, clock=clock)
    with pytest.raises(AccountFrozenError, match="Счёт заблокирован"):
        service.transfer("a1", "a2", 50)
    assert source.balance == 100


def test_self_transfer_rejected(repo, customer_two, exchange_stub, clock):
    with pytest.raises(InvalidAmountError, match="Некорректная сумма"):
        TransferService(repo, exchange_stub, clock=clock).transfer("a1", "a1", 1)


def test_bad_fx_rate(repo, customer_two, exchange_stub, clock):
    customer_two[1].deposit(100)
    AccountService(repo, clock=clock).open("usd", "c1", currency="USD")
    exchange_stub.get_rate.side_effect = None
    exchange_stub.get_rate.return_value = Decimal("0")
    with pytest.raises(InvalidAmountError, match="Некорректная сумма"):
        TransferService(repo, exchange_stub, clock=clock).transfer("a1", "usd", 10)

import pytest
from bank.models.customer import Customer
from bank.services.account_service import AccountService
from bank.exceptions import AccountFrozenError, AccountNotFoundError


def test_open_freeze_unfreeze_close(repo, clock):
    repo.add_customer(Customer("u", "Клиент", "a@b.org"))
    service = AccountService(repo, clock=clock)
    acc = service.open("a", "u")
    service.freeze("a")
    with pytest.raises(AccountFrozenError, match="Счёт заблокирован"):
        acc.deposit(1)
    service.unfreeze("a")
    acc.deposit(10)
    with pytest.raises(ValueError, match="ненулевым балансом"):
        service.close("a")
    acc.withdraw(10)
    service.close("a")
    with pytest.raises(AccountNotFoundError, match="Счёт не найден"):
        repo.get_account("a")


def test_unknown_kind(repo):
    repo.add_customer(Customer("u", "Имя", "x@y.ru"))
    with pytest.raises(ValueError, match="Неизвестный тип счёта"):
        AccountService(repo).open("a", "u", "unknown")

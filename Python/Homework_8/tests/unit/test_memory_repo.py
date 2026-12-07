import pytest
from bank.exceptions import AccountNotFoundError
from bank.models.customer import Customer
from bank.models.account import DebitAccount
from bank.repositories.memory_repo import MemoryRepository


def test_repository_duplicates_and_missing(repo):
    customer = Customer("c", "Имя", "x@y.ru")
    repo.add_customer(customer)
    with pytest.raises(ValueError, match="Клиент уже существует"):
        repo.add_customer(customer)
    with pytest.raises(KeyError, match="Клиент не найден"):
        repo.get_customer("missing")
    with pytest.raises(KeyError, match="Клиент не найден"):
        repo.add_account(DebitAccount("a", "missing"))
    acc = DebitAccount("a", "c")
    repo.add_account(acc)
    with pytest.raises(ValueError, match="Счёт уже существует"):
        repo.add_account(acc)
    assert customer.account_ids == ["a"]
    repo.remove_account("a")
    assert customer.account_ids == []
    with pytest.raises(AccountNotFoundError, match="Счёт не найден"):
        repo.get_account("a")

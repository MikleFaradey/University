import pytest
from bank.models.customer import Customer


def test_customer_valid_and_accounts():
    c = Customer("id", "Тест Клиент", "user@example.org")
    assert c.account_ids == []


@pytest.mark.parametrize("email", ["", "user", "user@", "@mail.ru", "a b@mail.ru"])
def test_customer_invalid_email(email):
    with pytest.raises(ValueError, match="Некорректный email"):
        Customer("id", "Имя", email)


@pytest.mark.parametrize("customer_id,name", [("", "Имя"), ("id", " ")])
def test_customer_invalid_identifiers(customer_id, name):
    with pytest.raises(ValueError, match="идентификатор и ФИО"):
        Customer(customer_id, name, "a@b.org")

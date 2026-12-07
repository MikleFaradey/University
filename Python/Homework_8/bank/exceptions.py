"""Domain-specific errors with stable, testable messages."""

class BankError(Exception):
    """Base error of the bank domain."""


class InsufficientFundsError(BankError):
    def __init__(self):
        super().__init__("Недостаточно средств")


class InvalidAmountError(BankError):
    def __init__(self, value=None):
        super().__init__(f"Некорректная сумма: {value}")


class AccountFrozenError(BankError):
    def __init__(self, account_id):
        super().__init__(f"Счёт заблокирован: {account_id}")


class AccountNotFoundError(BankError):
    def __init__(self, account_id):
        super().__init__(f"Счёт не найден: {account_id}")


class DailyLimitExceededError(BankError):
    def __init__(self):
        super().__init__("Превышен дневной лимит переводов")


class WithdrawalLimitError(BankError):
    def __init__(self):
        super().__init__("Превышен лимит снятий за месяц")


class CurrencyServiceError(BankError):
    def __init__(self, message="Сервис валют недоступен"):
        super().__init__(message)

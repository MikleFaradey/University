"""Customer validation."""
from dataclasses import dataclass, field
import re


@dataclass
class Customer:
    customer_id: str
    full_name: str
    email: str
    account_ids: list[str] = field(default_factory=list)

    def __post_init__(self):
        if not self.customer_id.strip() or not self.full_name.strip():
            raise ValueError("Укажите идентификатор и ФИО клиента")
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", self.email):
            raise ValueError("Некорректный email")

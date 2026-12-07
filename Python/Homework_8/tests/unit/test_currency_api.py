import pytest
from bank.external.currency_api import CurrencyAPI


def test_currency_abstract_interface():
    with pytest.raises(TypeError, match="abstract"):
        CurrencyAPI()

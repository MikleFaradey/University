import pytest


@pytest.fixture
def long_text():
    """Realistic text reused by several independent tests."""
    return """Python помогает писать тесты. Тесты делают Python надёжнее!
    Тесты помогают команде. Python, Python и ещё Python."""

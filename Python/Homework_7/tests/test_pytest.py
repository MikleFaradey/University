"""Parametrized tests, shared fixture, and controlled external dependencies."""
from datetime import datetime as RealDateTime
from unittest.mock import Mock, patch

import pytest
import requests

import text_utils
from text_utils import capitalize_words, get_quote, greeting, is_palindrome, word_count


@pytest.mark.parametrize("value,expected", [
    ("топот", True),
    ("А роза упала на лапу Азора!", True),
    ("Python", False),
    ("", True),
    ("KaYaK", True),
    ("123 321", True),
    ("abc cba!", True),
])
def test_palindrome_parametrized(value, expected):
    assert is_palindrome(value) is expected


def test_word_count_repeats_case_punctuation():
    assert word_count("Кот, кот! Пёс. КОТ?") == {"кот": 3, "пёс": 1}


def test_word_count_empty():
    assert word_count("") == {}


def test_word_count_invalid():
    with pytest.raises(TypeError, match="Ожидается строка"):
        word_count(17)


def test_long_fixture_counts(long_text):
    result = word_count(long_text)
    assert result["python"] == 5
    assert result["тесты"] == 3


def test_long_fixture_is_not_palindrome(long_text):
    assert is_palindrome(long_text) is False


@pytest.mark.parametrize("hour,expected", [
    (0, "Доброе утро"),
    (11, "Доброе утро"),
    (12, "Добрый день"),
    (17, "Добрый день"),
    (18, "Добрый вечер"),
    (23, "Добрый вечер"),
])
def test_greeting_with_fake_clock(hour, expected):
    class FakeDateTime:
        @classmethod
        def now(cls):
            return RealDateTime(2026, 12, 3, hour, 0)

    with patch.object(text_utils, "datetime", FakeDateTime):
        assert greeting() == expected


def test_quote_success():
    response = Mock()
    response.json.return_value = {"text": "Проверяемый ответ"}
    with patch.object(text_utils.requests, "get", return_value=response) as http:
        assert get_quote() == "Проверяемый ответ"
    http.assert_called_once_with("https://api.example.com/quote")
    response.raise_for_status.assert_called_once_with()


def test_quote_http_error():
    response = Mock()
    response.raise_for_status.side_effect = requests.HTTPError("503 Service Unavailable")
    with patch.object(text_utils.requests, "get", return_value=response):
        with pytest.raises(requests.HTTPError, match="503"):
            get_quote()


@pytest.mark.parametrize("value,expected", [
    ("привет мир", "Привет Мир"),
    ("hELLO, wORLD!", "Hello, World!"),
    ("  две   строки\nи пробелы  ", "  Две   Строки\nИ Пробелы  "),
    ("hello-world", "Hello-World"),
    ("", ""),
    ("число 123 и Python3", "Число 123 И Python3"),
])
def test_capitalize_words(value, expected):
    assert capitalize_words(value) == expected


def test_capitalize_words_type_error():
    with pytest.raises(TypeError, match="Ожидается строка"):
        capitalize_words(None)

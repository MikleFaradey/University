"""Text utilities used as a small example for deterministic testing."""

from datetime import datetime
import re

import requests


def is_palindrome(text: str) -> bool:
    cleaned = "".join(ch.lower() for ch in text if ch.isalnum())
    return cleaned == cleaned[::-1]


def word_count(text: str) -> dict[str, int]:
    if not isinstance(text, str):
        raise TypeError("Ожидается строка")
    result: dict[str, int] = {}
    for word in text.lower().split():
        word = word.strip(".,!?")
        if word:
            result[word] = result.get(word, 0) + 1
    return result


def greeting() -> str:
    hour = datetime.now().hour
    if hour < 12:
        return "Доброе утро"
    if hour < 18:
        return "Добрый день"
    return "Добрый вечер"


def get_quote() -> str:
    response = requests.get("https://api.example.com/quote")
    response.raise_for_status()
    return response.json()["text"]


def capitalize_words(text: str) -> str:
    """Capitalize each alphabetic word, preserving punctuation and spaces.

    Examples: 'пРИВЕТ, мИР!' -> 'Привет, Мир!'; 'hello-world' -> 'Hello-World'.
    """
    if not isinstance(text, str):
        raise TypeError("Ожидается строка")
    # The Unicode-aware expression matches letter groups (not numbers/underscores).
    return re.sub(r"[^\W\d_]+", lambda match: match.group().capitalize(), text, flags=re.UNICODE)

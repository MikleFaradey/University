import re

def capitalize_words(text: str) -> str:
    if not isinstance(text, str):
        raise TypeError('Ожидается строка')
    return re.sub(r'[^\W\d_]+', lambda m: m.group().capitalize(), text, flags=re.UNICODE)

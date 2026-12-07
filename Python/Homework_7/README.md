# Домашнее задание № 7 — основы тестирования кода на Python

**Дисциплина:** программирование на Python, ИУ8-13М.  
**Работа:** `dz-7.md` из [репозитория преподавателя](https://github.com/Kulikova-A18/python-iu8-13M-2026-2027/blob/main/dz-7.md).  
**Исполнитель:** Бочкарев М. А.

## Цель

Освоить модульные тесты на `unittest` и `pytest`, параметризацию, фикстуры, подмену зависимостей (`mock`), цикл TDD и измерение покрытия исходного кода.

## Структура

```text
Homework_7/
├── text_utils.py                  # проверяемые функции
├── tests/
│   ├── test_unittest.py          # 5 тестов unittest
│   ├── test_pytest.py            # тесты pytest, параметризация и mock
│   └── conftest.py              # повторно используемая фикстура
├── tdd/                          # исходники и подлинные выводы Red/Green/Refactor
├── htmlcov/                      # HTML-покрытие
├── docs/
│   ├── screenshots/              # изображения из результатов тестов
│   └── evidence/tests_actual.log
├── requirements.txt
├── pytest.ini
├── REPORT.md                     # отчёт в Markdown
└── README.md
```

## Установка и запуск

Выполнить из каталога `Python/Homework_7`:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py -m pytest -v --cov=text_utils --cov-report=term-missing --cov-report=html
```

При запуске на Linux/macOS вместо `py` использовать `python3`, а для активации — `source .venv/bin/activate`.

Отдельный запуск `unittest`:

```powershell
py -m unittest discover -s tests -p test_unittest.py -v
```

HTML-отчёт покрытия открывается из `htmlcov/index.html`. Тесты `get_quote` не делают HTTP-запросов: функция `requests.get` заменена `unittest.mock.patch`.

## Выполненные требования

| Требование | Реализация |
|---|---|
| `is_palindrome`: не менее 5 `unittest` | `tests/test_unittest.py` |
| Параметризация `pytest` | `tests/test_pytest.py` |
| `word_count` и исключения | `tests/test_pytest.py` |
| Фикстура с длинным текстом в двух тестах | `tests/conftest.py` |
| Утро, день, вечер с подменой времени | `tests/test_pytest.py` |
| Успех и HTTP-ошибка с mock | `tests/test_pytest.py` |
| Red → Green → Refactor | `tdd/`; см. `REPORT.md` |
| Покрытие ≥ 90 % | 100 % покрытия операторов `text_utils.py` |

## Фактический результат

**32 теста прошли**, `text_utils.py` — **100 % statement coverage (30 операторов)**. Числа получены в среде Linux, Python 3.13.5, pytest 9.0.2; на компьютере пользователя результаты могут отличаться при изменении кода или окружения. Покрытие строк не гарантирует отсутствие ошибок: отдельные ветви и неописанные случаи могут оставаться непроверенными.

![Результат выполнения pytest](docs/screenshots/pytest_result.png)

Полная последовательность проверки и выводы: [REPORT.md](REPORT.md). Сохранившийся фактический вывод тестов: [tests_actual.log](docs/evidence/tests_actual.log).

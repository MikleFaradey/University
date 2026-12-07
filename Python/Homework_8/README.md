# Домашнее задание № 8 — модульная банковская система с тестированием

**Дисциплина:** программирование на Python, ИУ8-13М.  
**Исполнитель:** Бочкарев М. А.  
**Основание:** [ДЗ-8 из репозитория преподавателя](https://github.com/Kulikova-A18/python-iu8-13M-2026-2027/blob/main/dz-8.md).

## Архитектура

Проект создан как отдельная **тестируемая банковская модель**: ранее выполненное ДЗ-5 в [`Python/Homework_5`](https://github.com/MikleFaradey/University/tree/master/Python/Homework_5) использует другую плагинную архитектуру и не менялось. В этой работе используются типы `Decimal`, `Customer`, `Account` и специализированные сервисы.

```mermaid
flowchart TD
  C[Customer] --> AR[MemoryRepository]
  AR --> AS[AccountService]
  AR --> TS[TransferService]
  AR --> RS[ReportService]
  AS --> A[Account]
  A --> D[DebitAccount]
  A --> S[SavingsAccount]
  A --> CR[CreditAccount]
  TS --> FX[CurrencyAPI / stub]
  RS --> FX
  IS[InterestService] --> S
```

```text
Homework_8/
├── bank/
│   ├── exceptions.py
│   ├── models/{customer,account,transaction}.py
│   ├── repositories/memory_repo.py
│   ├── services/{account,transfer,interest,report}_service.py
│   └── external/currency_api.py
├── tests/
│   ├── conftest.py
│   ├── unit/                 # независимые модульные тесты
│   └── integration/          # сквозные сценарии
├── htmlcov/                  # отчёт о покрытии
├── docs/screenshots/
├── docs/evidence/
├── pytest.ini
├── requirements.txt
├── REPORT.md
└── README.md
```

## Установка и тестирование

В терминале Windows PowerShell из каталога `Python/Homework_8`:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py -m pytest -v --cov=bank --cov-report=term-missing --cov-report=html
py -m pytest -m "not integration" -v
py -m pytest -m integration -v
```

На Linux/macOS заменить `py` на `python3` и активировать окружение командой `source .venv/bin/activate`. Открыть HTML-покрытие можно в `htmlcov/index.html`.

## Выбор фикстур и тестовых зависимостей

- `repo`, `clock`, `customer_two`, `funded_account`, `exchange_stub` — **scope=function**: их состояния могут изменяться между проверками, поэтому каждый тест получает независимое окружение.
- `initial_date` — **scope=module**: неизменяемая дата может использоваться всеми тестами модуля.
- `exchange_stub` использует `Mock(spec=CurrencyAPI)` и фиксированные курсы. Внешний HTTP-сервис не вызывается.
- `clock` — управляемые часы: позволяют проверить месячный лимит снятий, ежемесячные проценты и суточный лимит переводов без реального ожидания.

## Поведение системы

| Модуль | Возможности |
|---|---|
| `Customer` | Идентификатор, ФИО, валидация email, список счетов |
| `DebitAccount` | Нельзя списать больше баланса |
| `SavingsAccount` | До 3 снятий за календарный месяц, ежемесячные проценты |
| `CreditAccount` | Допускается отрицательный баланс в пределах кредитного лимита |
| `TransferService` | Межклиентские переводы, лимит в сутки, FX-конвертация, атомарный откат при сбое |
| `ReportService` | Выписка за период, совокупный баланс клиента в выбранной валюте |
| `CurrencyAPI` | Абстрактный контракт внешнего поставщика курсов |

Все денежные значения в доменной модели представлены `Decimal`; перевод использует блокировку репозитория, снимки обоих счетов и откат **баланса, истории и счётчиков снятий** при исключении на зачислении. Для учебного проекта хранилище находится в памяти; это не реализация реальных банковских транзакций в СУБД.

## Результаты

При локальном запуске прошли **48 тестов**, покрытие пакета `bank` составило **100 % операторов (273 оператора)**. Отчёт: [REPORT.md](REPORT.md), полная консольная запись: [`docs/evidence/tests_actual.log`](docs/evidence/tests_actual.log).

![Вывод pytest](docs/screenshots/pytest_result.png)

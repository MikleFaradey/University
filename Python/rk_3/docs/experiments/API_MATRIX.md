# Матрица HTTP-маршрутов и ролей испытательного стенда

Маршруты взяты из контракта [Homework_6](../../../Homework_6), доступность схем OpenAPI подтверждена `spec-task`, `spec-notification`, `spec-audit` при настоящем HTTP-прогоне baseline. Матрица не является исчерпывающим перечнем всех параметров; отражает области, релевантные РК-3.

| Сервис | Метод / маршрут | Роль/доступ | Проверка аудитора |
|---|---|---|---|
| Task | `GET /health`, `GET /openapi.json` | Без аутентификации | `health-task`, `spec-task`, latency |
| Task | `POST /auth/login-json` | Любой, по учётным данным | `admin`, `bad-password` |
| Task | `GET /departments`, `GET /employees` | Аутентифицированный | `departments`, `anonymous-task` |
| Task | `POST /employees`, `PATCH /employees/{id}/state` | Администратор | Создание тестовых пользователей, `deactivate` |
| Task | `POST /tasks`, `GET /tasks`, `GET /tasks/{id}` | По доступной роли и отделу | `new-lifecycle`, `foreign-get`, `foreign-list` |
| Task | `POST /tasks/{id}/status` | По статусу, отделу и исполнителю | `jump`, `accept`, `review`, `approve`, `race-*` |
| Task | `PATCH /tasks/{id}` | Автор/менеджер, только открытая задача | `closed-patch`, `unchanged-closed` |
| Task | `POST /tasks/{id}/transfer` | Разрешённые субъекты | `transfer` |
| Task | `GET /outbox`, `POST /outbox/retry` | Только администратор | `admin-only`, `retry` |
| Notification | `GET /health`, `GET /openapi.json` | Без аутентификации | `health-notification`, `spec-notification` |
| Notification | `POST /events` | Служебный ключ | `internal-notification` |
| Notification | `GET /notifications` | Авторизованная роль | `notifications`, `foreign-notification`, `revocation-notification` |
| Audit | `GET /health`, `GET /openapi.json` | Без аутентификации | `health-audit`, `spec-audit` |
| Audit | `POST /events` | Служебный ключ | `internal-audit` |
| Audit | `GET /audit` | Администратор/менеджер | `audit-role`, `audit-events`, `audit-readonly` |

Состояния задачи: `new → in_progress → on_review → done`, переход в `rejected` возможен из `in_progress` и `on_review` с обязательным комментарием. Передача в другой отдел может переводить задачу обратно в `new`. Закрытые `done`/`rejected` должны запрещать изменение и повторное принятие.

**Проверка отзыва JWT** намеренно выделена отдельно от исходного контракта, поскольку является усиленной политикой (`policy FAIL`).

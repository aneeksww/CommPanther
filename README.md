# CommPanther

Десктопное приложение для обработки писем Gmail с помощью ИИ.
Проект состоит из двух независимых процессов:

1. **UI** (`commpanther.ui`) — окно CustomTkinter, настройки и управление.
2. **Фоновый сервис** (`commpanther.service`) — Gmail, LLM, Google Docs и
   Google Calendar.

Процессы общаются по локальному TCP-IPC (`127.0.0.1`) с токеном из
`service.lock`. Поэтому окно можно закрыть, а сервис продолжит работу.

## Что уже работает

| Этап | Результат |
|---|---|
| 0–2 | Макет окна, тексты ошибок, настройки в JSON и их валидация |
| 3 | Google Calendar: событие из подтверждённого дедлайна, напоминания |
| 4 | Разделение UI и сервиса, IPC, detached-запуск, единственный экземпляр |
| 5 | Окно на реальном IPC: статусы, кнопки, настройки, ошибки |
| 6 | Тесты, инструкция пользователя, демо-сценарий, проверка окружения |

Тесты: **98 passed** (`tests/unit` и `tests/ui`). Старые тесты ветки
`gri.n` сохранены в `legacy_tests/` как справочник и не собираются pytest.

## Архитектура

```
src/commpanther/
├── config.py           пути, AppSettings, SettingsStore, parse_*
├── constants.py        состояния, методы IPC, тексты UI и ошибок
├── errors.py           AppError и иерархия ошибок
├── launcher.py         detached-запуск сервиса
├── logging_setup.py    JSON-логи с редактированием секретов
├── core/               конвейер обработки письма и Gmail-синхронизация
├── integrations/       Gmail, LLM, Google Docs, Calendar, OAuth
├── models/             доменные модели (RawEmail, AnalysisResult, статус)
├── service/            демон, контроллер, IPC-сервер
├── storage/            локальное JSON-хранилище и заготовка PostgreSQL
└── ui/                 окно, презентер, IPC-клиент, ServiceBridge, настройки
```

Ключевые классы UI:

- `ServiceBridge` — замена прежнему in-process `ServiceController`:
  `status()`, `start()`, `stop()`, `process_now()`, `update_settings()`;
- `MainWindowPresenter` — сценарии окна и маппинг `get_status` в состояния;
- `MainWindowView` — пассивное представление с методами `render_*`;
- `SettingsService` — валидация формы и работа с `SettingsStore`.

## Быстрый старт

```powershell
cd C:\Users\ASTRONIK\PycharmProjects\CommPanther

# 1. Окружение (venv уже создан)
.\.venv\Scripts\python.exe -m pip install -e .

# 2. Проверка
.\.venv\Scripts\python.exe scripts\check_environment.py

# 3. Тесты
.\.venv\Scripts\python.exe -m pytest

# 4. Окно
.\.venv\Scripts\python.exe main.py
# или
.\.venv\Scripts\python.exe -m commpanther.ui
```

В PyCharm: откройте каталог проекта, выберите интерпретатор
`.venv\Scripts\python.exe` и запустите `main.py`.

Ярлыки: `scripts\run_ui.bat`, `scripts\run_tests.bat`.

## Запуск и остановка сервиса

Из окна: **Запустить сервис** → создаётся отдельный процесс.
Закрытие окна крестиком **не останавливает** сервис.

Из терминала:

```powershell
# запуск отдельного процесса
.\.venv\Scripts\python.exe scripts\start_service.py

# проверка живости
.\.venv\Scripts\python.exe scripts\service_control.py ping
.\.venv\Scripts\python.exe scripts\service_control.py status

# остановка
.\.venv\Scripts\python.exe scripts\service_control.py stop
```

Сервис хранит lock-файл:
`%LOCALAPPDATA%\CommPanther\runtime\service.lock`.
Второй экземпляр не запускается: при старте проверяется `ping`.

## Авторизация Google

1. Получите `client_secret.json` в Google Cloud Console.
2. Положите его в `%LOCALAPPDATA%\CommPanther\auth\client_secret.json`
   (альтернатива — `secrets/client_secret.json` в проекте).
3. Выполните вход:

```powershell
.\.venv\Scripts\python.exe scripts\google_login.py
```

Токен сохраняется в `%LOCALAPPDATA%\CommPanther\auth\token.json`.
Нужные scopes: Gmail (readonly), Docs, Drive (file), Calendar (events).

Если токена нет, сервис переходит в состояние `error` с
`needs_auth = true`, а окно показывает «Нужна авторизация Google».

## Настройки

Файл: `%LOCALAPPDATA%\CommPanther\settings.json`.

```json
{
  "check_interval_minutes": 15,
  "calendar_enabled": false,
  "reminders_count": 2
}
```

| Параметр | Пределы | По умолчанию |
|---|---|---|
| `check_interval_minutes` | 1…1440 | 15 |
| `calendar_enabled` | true/false | false |
| `reminders_count` | 0…5 (0 — без напоминаний) | 2 |

Файл пишется атомарно. Настройки сохраняются, даже если сервис не
запущен; IPC-команда `update_settings` отправляется только живому сервису.
Подробнее — [docs/settings.md](docs/settings.md).

## Google Calendar

`commpanther/integrations/calendar_client.py`:

- создаёт событие только для подтверждённого будущего дедлайна
  (решение принимает `core/pipeline.py`);
- добавляет название, начало/конец, описание и ссылку на письмо;
- ставит 0–5 напоминаний из `REMINDER_MINUTES`;
- сохраняет `calendar_event_id` через `ProcessedEmailStore` (без второго
  механизма дедупликации);
- возвращает безопасные `AppError` с кодами `CALENDAR_*`;
- принимает `credentials` снаружи, поэтому тестируется на моках.

## Тесты

```powershell
.\.venv\Scripts\python.exe -m pytest
```

- `tests/unit/test_settings.py` — дефолты, пределы, JSON, атомарность;
- `tests/unit/test_calendar_client.py` — событие, напоминания, ошибки,
  пропуски, редактирование секретов;
- `tests/unit/test_service_bridge.py` — мёртвый/живой сервис, запуск,
  синхронизация настроек;
- `tests/unit/test_presenter.py` — сценарии окна без Tkinter;
- `tests/ui/test_main_window.py` — реальное окно; автоскип без графической
  среды.

## Сборка Windows

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
powershell -ExecutionPolicy Bypass -File scripts\build_windows.ps1
```

Скрипт собирает `CommPanther.exe` (UI) и `CommPantherService.exe`
(сервис). Требуется PyInstaller; результат кладётся в `dist/`.

## Ограничения

- Реальный OAuth, Gmail, LLM и PostgreSQL зависят от участников С и А.
- Calendar-клиент проверен на моках; реальные события требуют токена.
- Google Docs и Windows-сборка — зона С.
- В интерфейсе и логах нет токенов, паролей и содержимого писем.

## Документация

- [docs/architecture.md](docs/architecture.md) — слои и два процесса.
- [docs/ipc_contract.md](docs/ipc_contract.md) — методы и поля статуса.
- [docs/user_guide.md](docs/user_guide.md) — инструкция пользователя.
- [docs/demo_scenario.md](docs/demo_scenario.md) — сценарий демонстрации.
- [docs/settings.md](docs/settings.md) — настройки и пределы.
- [docs/acceptance_checklist.md](docs/acceptance_checklist.md) — приёмка.
- [docs/errors_logging.md](docs/errors_logging.md) — каталог ошибок.
- [docs/plan_N.md](docs/plan_N.md) — план части Н.

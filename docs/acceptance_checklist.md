# Чек-лист приёмки части Н

Дата проверки: 11 декабря 2026.
Окружение: Windows 11, Python 3.12.0, CustomTkinter 6.0.0.
Режим: два процесса (UI + сервис), локальный IPC, тесты на моках.

## Этап 4. UI на реальном IPC

| Проверка | Результат | Чем подтверждено |
|---|---|---|
| При открытии показывается фактический статус | ✅ | `tests/ui/test_main_window.py` |
| Сервис не запускается автоматически | ✅ | `ServiceBridge.status()` + стартовый экран |
| «Запустить сервис» не создаёт второй экземпляр | ✅ | `tests/unit/test_service_bridge.py::test_start_does_not_launch_second_instance` |
| «Остановить сервис» отправляет `stop` | ✅ | `test_stop_and_process_now_use_ipc` |
| «Обработать сейчас» отправляет `process_now` | ✅ | `test_stop_and_process_now_use_ipc` |
| Результат обработки: `processed_count`, `last_run_at`, `last_error` | ✅ | `test_presenter.py::test_process_now_starts_and_tick_reports_result` |
| Закрытие окна не отправляет `stop` | ✅ | `test_closing_window_does_not_stop_service` |
| Повторное открытие показывает работающий сервис | ✅ | `test_window_shows_running_service` |
| Ошибки только через `user_message` / статус | ✅ | `test_presenter.py`, `test_calendar_client.py` |

## Этап 5. Сценарии окна

| Проверка | Результат | Чем подтверждено |
|---|---|---|
| Статус «Остановлен» и доступность кнопок | ✅ | `test_window_opens_with_stopped_service` |
| Статус «Работает» | ✅ | `test_window_shows_running_service` |
| «Нужна авторизация Google» | ✅ | `test_window_shows_needs_auth` |
| Статус «Ошибка» | ✅ | `test_window_shows_error` |
| Настройки по умолчанию в форме | ✅ | `test_presenter.py::test_initialize_renders_settings_and_stopped_status` |
| Сохранение настроек в JSON | ✅ | `test_window_saves_settings_to_file` |
| Некорректный интервал отклоняется | ✅ | `test_window_shows_field_error` |
| Некорректные напоминания отклоняются | ✅ | `test_settings.py`, `test_presenter.py` |
| Напоминания 0–5 допустимы | ✅ | `test_calendar_client.py::test_build_reminders_count_and_limits` |
| Calendar можно отключить | ✅ | `test_calendar_client.py`, настройки |
| Настройки переживают перезапуск | ✅ | `test_service_bridge.py::test_update_settings_writes_file_when_service_dead` |
| Сброс не меняет файл до сохранения | ✅ | `test_presenter.py::test_reset_settings_shows_defaults` |
| Повреждённый JSON не роняет окно | ✅ | `test_settings.py::test_service_wraps_corrupted_file_into_config_error` |
| Секреты не попадают в сообщения/логи | ✅ | `test_calendar_client.py::test_logging_redacts_secrets` |

## Этап 6. Документация и демо

| Проверка | Результат | Чем подтверждено |
|---|---|---|
| Установка и запуск по README | ✅ | `README.md`, `check_environment.py` |
| Инструкция пользователя | ✅ | `docs/user_guide.md` |
| Сценарий демонстрации | ✅ | `docs/demo_scenario.md` |
| Настройки и пределы | ✅ | `docs/settings.md` |
| Контракт IPC | ✅ | `docs/ipc_contract.md` |
| Архитектура двух процессов | ✅ | `docs/architecture.md` |

## Бизнес-логика и Calendar

| Проверка | Результат | Чем подтверждено |
|---|---|---|
| Событие только при `confirmed` и будущем дедлайне | ✅ | `test_calendar_client.py::test_event_created_only_for_confirmed_future_deadline` |
| Название, начало/конец, описание, ссылка | ✅ | `test_build_event_contains_required_fields` |
| Напоминания 0–5, смещения 0…40320 | ✅ | `test_build_reminders_count_and_limits` |
| Пустой id события — ошибка | ✅ | `test_create_event_requires_event_id` |
| Ошибки API → `AppError` с кодами `CALENDAR_*` | ✅ | `test_create_event_maps_api_errors` |
| Пропуск без дедлайна — `CalendarSkipped` | ✅ | `test_build_event_skips_without_deadline` |
| Клиент принимает credentials снаружи | ✅ | `CalendarClient(credentials)` |

## Команды приёмки

```powershell
cd C:\Users\ASTRONIK\PycharmProjects\CommPanther

# 1. Окружение
.\.venv\Scripts\python.exe scripts\check_environment.py

# 2. Все тесты
.\.venv\Scripts\python.exe -m pytest

# 3. Окно
.\.venv\Scripts\python.exe main.py

# 4. Сервис
.\.venv\Scripts\python.exe scripts\start_service.py
.\.venv\Scripts\python.exe scripts\service_control.py ping
.\.venv\Scripts\python.exe scripts\service_control.py stop
```

Ожидается:

- проверка окружения: все `[OK]`;
- тесты: **98 passed**;
- окно открывается; сервис запускается и переживает закрытие окна;
- `ping` после остановки возвращает `SERVICE_NOT_RUNNING`.

## Что остаётся за другими участниками

| Работа | Владелец |
|---|---|
| Реальный OAuth и Gmail-цикл | С |
| LLM-сервис и Google Docs | С |
| PostgreSQL-хранилище | А |
| Windows-сборка и подпись | С |
| Сквозной Gmail → ИИ → Docs → Calendar | С и А |

## Известные ограничения

- Calendar проверен на моках; реальные события требуют токена.
- Без `client_secret.json` сервис показывает `needs_auth`.
- `legacy_tests/` — справочник старой ветки, в pytest не входит.

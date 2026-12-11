# Чек-лист приёмки части Н

Дата проверки: 5 декабря 2026.
Окружение: Windows 11, Python 3.12.0, CustomTkinter 6.0.0.
Режим: тестовые данные, без OAuth, IPC и БД.

## Этап 5. Пользовательские сценарии

| Проверка | Результат | Чем подтверждено |
|---|---|---|
| Окно запускается и показывает статус «Остановлен» | ✅ | `tests/ui/test_main_window.py::TestWindowState::test_initial_state` |
| «Запустить сервис» переводит в «Работает» | ✅ | `test_start_and_stop` |
| «Остановить сервис» возвращает в «Остановлен» | ✅ | `test_start_and_stop` |
| «Обработать сейчас» недоступна до запуска | ✅ | `test_process_now_requires_running_service` |
| Обработка показывает «Обрабатывает письма», затем результат | ✅ | `test_processing_flow` |
| Остановка во время обработки отменяет завершение | ✅ | `test_stop_cancels_processing` |
| Настройки по умолчанию отображаются в форме | ✅ | `test_defaults_are_shown` |
| Корректные настройки сохраняются в JSON | ✅ | `test_valid_settings_are_saved` |
| Некорректный интервал отклоняется | ✅ | `test_invalid_interval_is_rejected` |
| Некорректный интервал не перезаписывает файл | ✅ | `test_invalid_interval_does_not_overwrite_saved_value` |
| Некорректное число напоминаний отклоняется | ✅ | `test_invalid_reminders_are_rejected` |
| Напоминания 0, 1, 2 и 5 сохраняются | ✅ | `test_all_reminder_values_are_supported` |
| Google Calendar можно отключить | ✅ | `test_calendar_can_be_disabled` |
| Настройки сохраняются между запусками окна | ✅ | `test_settings_survive_window_restart` |
| Сброс не меняет файл до сохранения | ✅ | `test_reset_shows_defaults_but_does_not_save` |
| Повреждённый JSON не роняет окно | ✅ | `test_corrupted_settings_fall_back_to_defaults` |
| В сообщениях нет токенов и секретов | ✅ | `test_saved_error_text_has_no_secrets`, `test_api_error_does_not_leak_secrets` |
| Матрица доступности кнопок для всех состояний | ✅ | `tests/unit/test_state.py` |

## Бизнес-логика и ООП

| Проверка | Результат | Чем подтверждено |
|---|---|---|
| Дедлайн считается действительным только при подтверждении и достаточной уверенности | ✅ | `tests/unit/test_domain.py::TestAnalysisResult` |
| Конвейер создаёт событие для подтверждённого дедлайна | ✅ | `test_processing.py::TestSuccessfulProcessing` |
| Calendar можно отключить — письмо пропускается, а не падает | ✅ | `test_processing.py::TestSkippedProcessing` |
| Ошибка одного письма не останавливает остальные | ✅ | `test_processing.py::TestFailureIsolation` |
| Технические детали и секреты не попадают в отчёт | ✅ | `test_processing.py`, `test_service_controller.py` |
| Машина состояний запрещает недопустимые переходы | ✅ | `test_service_controller.py::TestTransitions` |
| Поздний callback после остановки игнорируется | ✅ | `test_service_controller.py::TestProcessing` |
| Настройки — единый источник истины для формы и конвейера | ✅ | `test_settings_service.py` |
| Сценарии окна тестируются без Tkinter | ✅ | `test_presenter.py` |

## Этап 6. Часть Н

| Проверка | Результат | Чем подтверждено |
|---|---|---|
| Установка и запуск на Windows по инструкции | ✅ | `scripts/check_environment.py`, ручной запуск `main.py` |
| Проверены все кнопки | ✅ | GUI-тесты этапа 5 |
| Проверены настройки и сообщения об ошибках | ✅ | GUI-тесты и unit-тесты |
| README и краткая инструкция пользователя готовы | ✅ | `README.md`, `docs/user_guide.md` |
| Сценарий демонстрации готов | ✅ | `docs/demo_scenario.md` |
| Пользователю понятно, как запустить и остановить сервис | ✅ | `docs/user_guide.md`, разделы 4 и 9 |

## Что заблокировано и кем

| Работа | Зависимость | Владелец |
|---|---|---|
| Реальная авторизация Google и браузерный OAuth | Общий механизм авторизации | С |
| Реальный запуск и остановка фонового сервиса | Этап 4, IPC | С |
| Проверка окна при уже работающем сервисе | Этап 4, IPC | С |
| Сквозной сценарий Gmail → ИИ → Docs → Calendar | Интеграция модулей | С и А |
| Сборка Windows-релиза | Этап 6 | С |
| Реальные события в Google Calendar | OAuth + подтверждённые дедлайны | С и А |

Эти пункты нельзя честно закрыть изолированно: они требуют модулей
других участников. Контракты для них зафиксированы в
`docs/ipc_contract.md` и `docs/architecture.md`.

## Команды приёмки

```powershell
cd C:\Users\ASTRONIK\PycharmProjects\CommPanther

# 1. Окружение
.\.venv\Scripts\python.exe scripts\check_environment.py

# 2. Все тесты
.\.venv\Scripts\python.exe -m pytest

# 3. Запуск окна
.\.venv\Scripts\python.exe main.py
```

Ожидается:

- проверка окружения: все `[OK]`;
- тесты: **195 passed**;
- окно открывается, кнопки и настройки работают по сценарию.

## Известные ограничения

- Окно не подключается к реальному фоновому сервису: конвейер выполняется
  в процессе приложения на тестовых адаптерах.
- Calendar-клиент проверен только на моках.
- Закрытие окна завершает приложение; в финальной версии сервис должен
  продолжать работу.
- Пароль, токены и содержимое писем в интерфейсе и логах не отображаются.

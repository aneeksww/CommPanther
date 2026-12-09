# Архитектура CommPanther

Структура каталогов и назначение модулей взяты из ветки `sam.s`
(`https://github.com/aneeksww/CommPanther.git`). В этой ветке был только
каркас; данный проект наполняет часть Н и добавляет тестируемое ядро
бизнес-логики.

## Слои и направление зависимостей

```
┌───────────────────────────────────────────────────────────────┐
│ presentation                          src/ui/                 │
│ MainWindowView (виджеты) ── MainWindowPresenter (сценарии)    │
└───────────────────────────────┬───────────────────────────────┘
                                │ вызовы сервисов, render_*
┌───────────────────────────────▼───────────────────────────────┐
│ application                           src/core/               │
│ EmailProcessingService, ServiceController, SettingsService    │
│ ports.py: EmailGateway, EmailAnalyzer, CalendarGateway        │
└───────────────────────────────┬───────────────────────────────┘
                                │ доменные модели
┌───────────────────────────────▼───────────────────────────────┐
│ domain                                src/models/             │
│ EmailMessage, Deadline, AnalysisResult, CalendarEvent,        │
│ ProcessingReport, ServiceStatus                               │
└───────────────────────────────────────────────────────────────┘

┌───────────────────────────────────────────────────────────────┐
│ adapters                                                      │
│ integrations/calendar_client.py  — Google Calendar            │
│ core/demo.py                     — тестовые Gmail/LLM/Calendar│
│ commpanther/config.py            — JSON-настройки             │
└───────────────────────────────────────────────────────────────┘
```

Правила:

- Зависимости направлены внутрь: `ui → core → models`.
- `models` не импортирует `core`, `ui` и внешние библиотеки.
- `core` зависит от портов (`Protocol`), а не от конкретных Gmail,
  Google или Tkinter.
- `integrations` реализует порты и ничего не знает про окно.
- `commpanther` — общий слой констант, ошибок, настроек и логирования.
- UI не содержит бизнес-правил: он только рисует то, что вернул
  презентер, и передаёт ему действия пользователя.

## Принципы ООП и SOLID в проекте

| Принцип | Где виден |
|---|---|
| Инкапсуляция | `ServiceController` скрывает переходы состояний; `SettingsService` — кэш и запись JSON |
| Абстракция | `EmailGateway`, `EmailAnalyzer`, `CalendarGateway` в `core/ports.py` |
| Полиморфизм | `EmailProcessingService` работает с любой реализацией портов: demo, Google, будущие Gmail/LLM |
| Единственная ответственность | модели хранят данные и правила, сервисы — сценарии, окно — отображение |
| Инверсия зависимостей | прикладной слой не импортирует Google-библиотеки; адаптер передаётся снаружи |
| Открытость/закрытость | новый источник писем добавляется реализацией порта, без правки конвейера |

## Каталоги

```
CommPanther/
├── docs/
│   ├── acceptance_checklist.md
│   ├── architecture.md
│   ├── demo_scenario.md
│   ├── errors_logging.md
│   ├── ipc_contract.md
│   ├── plan_N.md
│   ├── ui_mockup.md
│   └── user_guide.md
├── scripts/
│   ├── check_environment.py
│   ├── run_tests.bat
│   └── run_ui.bat
├── src/
│   ├── commpanther/
│   │   ├── config.py          # настройки, валидация, JSON
│   │   ├── constants.py       # значения по умолчанию, пределы, тексты
│   │   ├── errors.py          # иерархия ошибок
│   │   └── logging_setup.py   # файловый и консольный лог
│   ├── core/
│   │   ├── demo.py            # тестовые адаптеры Gmail/LLM/Calendar
│   │   ├── email_processing.py# конвейер обработки писем
│   │   ├── ports.py           # Protocol-интерфейсы
│   │   ├── service_controller.py # машина состояний
│   │   └── settings_service.py# прикладной сервис настроек
│   ├── integrations/
│   │   ├── calendar_client.py # событие + клиент Google Calendar
│   │   └── google_auth.py     # шов для OAuth (зона С)
│   ├── models/
│   │   ├── analysis.py        # категория, дедлайн, уверенность
│   │   ├── calendar.py        # событие и результат создания
│   │   ├── deadline.py        # value object дедлайна
│   │   ├── email.py           # письмо
│   │   ├── processing.py      # запись и отчёт обработки
│   │   └── service.py         # состояния и статус сервиса
│   ├── service/               # фоновый процесс и IPC (зона С)
│   ├── storage/               # PostgreSQL и репозитории (зона А)
│   └── ui/
│       ├── app.py             # точка входа UI
│       ├── ipc_client.py      # контракт и заглушка IPC (этап 4)
│       ├── main_window.py     # MainWindowView + корневое окно
│       ├── presenter.py       # MainWindowPresenter
│       └── state.py           # реэкспорт состояний (совместимость)
├── tests/
│   ├── conftest.py
│   ├── ui/
│   │   └── test_main_window.py
│   └── unit/
│       ├── test_calendar_client.py
│       ├── test_config.py
│       ├── test_domain.py
│       ├── test_presenter.py
│       ├── test_processing.py
│       ├── test_service_controller.py
│       ├── test_settings_service.py
│       └── test_state.py
├── main.py
├── pyproject.toml
└── requirements.txt
```

Пакеты `service` и `storage` остаются местами для модулей С и А.
`models` и `core` уже содержат независимое ядро, которое эти модули
смогут использовать или заменить своими адаптерами.

## Композиционный корень

Единственное место, где конкретные реализации собираются вместе, —
`src/ui/app.py::build_window()`:

```
SettingsService()
      │ current
      ▼
build_demo_controller(...)  ──►  CommPantherWindow(settings_service, service_controller)
```

При переходе на реальные Gmail, LLM и Google здесь достаточно заменить
demo-адаптеры на боевые. Окно, презентер и бизнес-правила не меняются.

## Поток настроек

```
settings.json
     │  SettingsStore.load()
     ▼
SettingsService.current()
     │
     ├─► форма окна (render_settings)
     │
     └─ ввод пользователя
            │ SettingsForm
            ▼
     SettingsService.save_form()
            │ parse_interval / parse_reminders_count
            ├─ ошибка ──► ConfigValidationError (поле → текст)
            ▼
     SettingsStore.save() ──► атомарная запись JSON
```

Схема файла:

```json
{
  "check_interval_minutes": 15,
  "calendar_enabled": true,
  "reminders_count": 2
}
```

Файл настроек не содержит секретов и не синхронизируется с БД.
`SettingsService` — единственный источник истины: и форма, и конвейер
обработки читают настройки у него, а не у виджетов.

## Поток обработки письма

```
EmailGateway.fetch_pending()
        │ Sequence[EmailMessage]
        ▼
EmailProcessingService.process_batch()
        │
        ├─ для каждого письма:
        │      EmailAnalyzer.analyze(email)
        │              │ AnalysisResult
        │              ├─ дедлайн не подтверждён / низкая уверенность
        │              │        └─► SKIPPED
        │              ▼
        │      build_event(...)  (adapters/calendar_client)
        │              ├─ Calendar выключен ──► SKIPPED
        │              ├─ нет/неверные данные ► FAILED
        │              ▼
        │      CalendarGateway.ensure_event(event)
        │              ├─ событие уже есть ──► created=False
        │              ├─ ошибка API ────────► FAILED
        │              └─ создано ───────────► PROCESSED
        ▼
ProcessingReport(records, started_at, finished_at)
        │ summary_text()
        ▼
ServiceController.finish_processing()
        │ ServiceStatus + отчёт
        ▼
MainWindowPresenter ──► MainWindowView.render_status/render_message
```

Ошибка одного письма не прерывает обработку остальных. Технические
подробности остаются в логе, а в интерфейс попадает только
`user_message` из иерархии `CommPantherError`.

## Машина состояний

```
        start()                begin_processing()
STOPPED ───────► RUNNING ───────────────────► PROCESSING
   ▲               │                              │
   │   stop()      │ stop()                       │ finish_processing()
   └───────────────┘                              ▼
                                              RUNNING
                                                 │
                                    ошибка ──────► ERROR
                                                 │
                                          start()│
                                                 ▼
                                              RUNNING
```

Переходы выполняет `ServiceController`; окно только отображает
`ServiceStatus`. Поэтому поздний callback после остановки не может
вернуть окно в состояние «Работает».

## Поток создания события Calendar

```
EmailProcessingService
    │ подтверждённый дедлайн + EmailMessage + AppSettings
    ▼
build_event(...)
    │
    ├─ Calendar выключен ─────────────► CalendarSkipped
    ├─ дедлайн не подтверждён ────────► CalendarSkipped
    ├─ нет/неверные данные ───────────► CalendarValidationError
    ▼
CalendarEvent (models.calendar)
    │
    ▼
GoogleCalendarClient.ensure_event(event, existing_event_id)
    │
    ├─ event_id уже существует ───────► CalendarCreationResult(created=False)
    └─ иначе events.insert ───────────► CalendarCreationResult(created=True)
                                             │
                                             ▼
                                     CalendarAPIError
```

Клиент принимает `service` снаружи. В тестах вместо Google используется
поддельный объект с цепочкой `events().insert(...).execute()`, поэтому
unit-тесты не требуют сети и токенов.

## Этап 4: подключение IPC

Сейчас `ui/ipc_client.py` содержит протокол `IpcClient` и
`StubIpcClient`. Когда С реализует фоновый процесс, окно заменит
`ServiceController` на клиент IPC, сохранив тот же контракт:

- `get_status()` → состояние, время и результат последней обработки;
- `start_service()`, `stop_service()`, `process_now()` → команды;
- окно не запускает второй экземпляр сервиса при повторном открытии.

Прикладной слой `EmailProcessingService` уже отделён от UI, поэтому его
можно перенести в фоновый процесс без переписывания бизнес-правил.

## Тестируемость интерфейса

`main_window.py` разделён на две части:

- `MainWindowView(CTkFrame)` — пассивное представление, методы
  `render_status`, `render_settings`, `render_message`;
- `CommPantherWindow(CTk)` — тонкая обёртка: заголовок, размер, закрытие.

Сценарии окна живут в `ui/presenter.py`. Презентер зависит от протокола
представления, поэтому его можно проверить обычным объектом
(`tests/unit/test_presenter.py`) без Tkinter.

GUI-тесты создают один Tk-корень на сессию и добавляют в него
`MainWindowView`. Это быстрее и стабильнее, чем создавать и уничтожать
корневое окно на каждый тест.

## Тестирование

- `tests/unit/test_config.py` — значения по умолчанию, границы, JSON,
  повреждённый файл, атомарность.
- `tests/unit/test_domain.py` — дедлайн, анализ, письмо, событие,
  отчёт и статус.
- `tests/unit/test_processing.py` — конвейер на фейковых портах:
  успех, пропуски, ошибки, изоляция сбоев, отсутствие секретов.
- `tests/unit/test_service_controller.py` — переходы состояний и
  поздние callback-и.
- `tests/unit/test_settings_service.py` — загрузка, сохранение,
  валидация и кэш настроек.
- `tests/unit/test_presenter.py` — сценарии окна без Tkinter.
- `tests/unit/test_calendar_client.py` — формирование события, пропуски,
  напоминания, дубликаты, ошибки API на моках, отсутствие секретов.
- `tests/unit/test_state.py` — состояния сервиса и матрица доступности
  кнопок.
- `tests/ui/test_main_window.py` — реальное окно на тестовых данных.
- GUI-тесты автоматически пропускаются, если графическая среда
  недоступна.
- Тесты не импортируют `googleapiclient`: библиотеки Google ставятся
  отдельно extra-зависимостью `calendar`.
- Всего **195 тестов**: 176 unit и 19 GUI.

## Зависимости

Обязательная: `customtkinter`.
Для реального Calendar: `google-api-python-client`, `google-auth`,
`google-auth-oauthlib`.
Для тестов: `pytest`.

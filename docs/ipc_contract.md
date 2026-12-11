# Контракт IPC

## Транспорт

Локальный TCP-сокет `127.0.0.1`, порт выбирает ОС. JSON-сообщения,
разделённые `\n`.

## Обнаружение

Файл `%LOCALAPPDATA%\CommPanther\runtime\service.lock`:

```json
{
  "pid": 1234,
  "port": 54321,
  "token": "...",
  "started_at": "2026-12-11T10:00:00+00:00",
  "version": "0.4.0"
}
```

## Безопасность

Каждый запрос содержит `auth_token` из lock-файла. Без токена —
`IPC_UNAUTHORIZED`. Токен не логируется.

## Формат запроса

```json
{ "id": "req", "method": "get_status", "params": {}, "auth_token": "..." }
```

## Формат ответа

Успех:

```json
{ "id": "req", "ok": true, "result": { } }
```

Ошибка:

```json
{
  "id": "req",
  "ok": false,
  "error": {
    "code": "IPC_CONNECTION_FAILED",
    "user_message": "Не удалось подключиться к сервису.",
    "retryable": true,
    "details": {}
  }
}
```

## Методы

| Метод | Параметры | Результат |
|---|---|---|
| `ping` | — | `pong`, `pid`, `version` |
| `get_status` | — | объект статуса (ниже) |
| `start` | — | `started` |
| `stop` | — | `stopping` |
| `process_now` | — | `accepted` |
| `update_settings` | `interval_minutes`, `calendar_enabled`, `reminders_count` | `updated` |

`update_settings`:

- `interval_minutes` — 1…1440;
- `calendar_enabled` — bool;
- `reminders_count` — 0…5 (0 — без напоминаний).

## Поля статуса

| Поле | Смысл |
|---|---|
| `text` | человекочитаемая подпись (опционально) |
| `state` | `stopped`, `starting`, `idle`, `processing`, `stopping`, `error` |
| `pid` | PID сервиса |
| `started_at` | время старта (ISO) |
| `last_run_at` | время последней обработки (ISO) |
| `next_run_at` | время следующей обработки (ISO) |
| `processed_count` | сколько писем обработано всего |
| `last_error` | безопасный текст последней ошибки |
| `needs_auth` | `true`, если нужна авторизация Google |
| `interval_minutes` | интервал из настроек |
| `calendar_enabled` | Calendar включён |
| `reminders_count` | количество напоминаний |

## Маппинг состояний в UI

| `state` | Подпись | Запуск / Стоп / Обработать |
|---|---|---|
| `stopped` или сервис не запущен | «Остановлен» | вкл / выкл / выкл |
| `starting` | «Запускается» | выкл / выкл / выкл |
| `idle` | «Работает» | выкл / вкл / вкл |
| `processing` | «Обрабатывает письма» | выкл / вкл / выкл |
| `stopping` | «Останавливается» | выкл / выкл / выкл |
| `error` | «Ошибка» + `last_error` | вкл / выкл / выкл |
| `needs_auth = true` | «Нужна авторизация Google» | по состоянию |

## Единственный экземпляр

При старте сервис читает lock и делает `ping`. Если сервис жив — новый
процесс завершается. Если lock устарел — перезаписывается. При остановке
lock удаляется.

## Жизненный цикл окна

- UI не запускает сервис автоматически;
- закрытие окна не отправляет `stop`;
- повторное открытие читает статус через `get_status`;
- `ServiceBridge.status()` возвращает `None` для
  `SERVICE_NOT_RUNNING`, `IPC_CONNECTION_FAILED`, `IPC_TIMEOUT`.

# Контракт IPC

## Транспорт
Локальный TCP-сокет 127.0.0.1, порт выбирает ОС. JSON-сообщения, разделённые \n.

## Обнаружение
Файл %LOCALAPPDATA%\CommPanther\runtime\service.lock:
{ "pid", "port", "token", "started_at", "version" }

## Безопасность
Каждый запрос содержит auth_token из lock. Без токена — IPC_UNAUTHORIZED.

## Формат запроса
{ "id", "method", "params", "auth_token" }

## Формат ответа
Успех: { "id", "ok": true, "result" }
Ошибка: { "id", "ok": false, "error": { code, user_message, retryable, details } }

## Методы
| Метод | Результат |
|---|---|
| ping | pong, pid, version |
| get_status | объект ServiceStatus |
| start | started |
| stop | stopping |
| process_now | accepted |
| update_settings | updated |

## Статусы сервиса
stopped, starting, idle, processing, stopping, error

## Единственный экземпляр
При старте сервис читает lock и делает ping. Если сервис жив — процесс завершается.
Если lock устарел — перезаписывается. При остановке lock удаляется.
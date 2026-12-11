# CommPanther — инструкция пользователя

## 1. Требования

- Windows 10 или 11.
- Python 3.11 или новее (в проекте уже есть `.venv`).
- Права на запись в `%LOCALAPPDATA%\CommPanther`.
- Для реальной работы с Google — `client_secret.json` и доступ в интернет.

## 2. Установка и проверка

```powershell
cd C:\Users\ASTRONIK\PycharmProjects\CommPanther
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe scripts\check_environment.py
```

Ожидается: все пункты `[OK]`, итог «окружение готово».

## 3. Запуск окна

**PyCharm:** откройте проект, выберите интерпретатор
`.venv\Scripts\python.exe` и запустите `main.py`.

**Терминал:**

```powershell
.\.venv\Scripts\python.exe main.py
```

**Ярлык:** `scripts\run_ui.bat`.

При открытии окно показывает фактический статус сервиса. Если сервис не
запущен — «Остановлен», кнопка «Запустить сервис» активна. Автоматически
сервис не стартует.

## 4. Кнопки

| Кнопка | Когда активна | Что делает |
|---|---|---|
| Запустить сервис | остановлен / ошибка | Запускает отдельный процесс и ждёт готовности |
| Остановить сервис | работает / обрабатывает | Отправляет IPC-команду `stop` |
| Обработать сейчас | работает | Запускает цикл обработки и показывает результат |

Статусы: «Остановлен», «Запускается», «Работает», «Обрабатывает письма»,
«Останавливается», «Ошибка», «Нужна авторизация Google».

## 5. Закрытие окна и повторное открытие

Закрытие крестиком **не останавливает** сервис. Проверить:

```powershell
.\.venv\Scripts\python.exe scripts\service_control.py ping
.\.venv\Scripts\python.exe scripts\service_control.py status
```

Откройте окно снова — оно покажет статус уже работающего сервиса и не
создаст второй экземпляр.

## 6. Обработка почты

1. Нажмите «Запустить сервис».
2. Дождитесь статуса «Работает».
3. Нажмите «Обработать сейчас».
4. Дождитесь результата: время последней обработки, число писем или
   текст ошибки.

Ошибки показываются только безопасным текстом (`user_message`), без
traceback и токенов.

## 7. Настройки

- Интервал проверки: 1…1440 минут.
- Google Calendar: включить/выключить.
- Напоминания: 0…5 (0 — без напоминаний).

Нажмите «Сохранить настройки». Файл:
`%LOCALAPPDATA%\CommPanther\settings.json`. Настройки переживают
перезапуск окна и сервиса. Подробнее — [settings.md](settings.md).

## 8. Авторизация Google

1. Получите `client_secret.json` в Google Cloud Console.
2. Положите файл в `%LOCALAPPDATA%\CommPanther\auth\client_secret.json`.
3. Выполните:

```powershell
.\.venv\Scripts\python.exe scripts\google_login.py
```

Токен сохранится в `%LOCALAPPDATA%\CommPanther\auth\token.json`.
Если токена нет, сервис покажет «Нужна авторизация Google».

## 9. Файлы и логи

| Что | Где |
|---|---|
| Настройки | `%LOCALAPPDATA%\CommPanther\settings.json` |
| Lock-файл сервиса | `%LOCALAPPDATA%\CommPanther\runtime\service.lock` |
| Логи | `%LOCALAPPDATA%\CommPanther\logs\*.log` |
| Google-токен | `%LOCALAPPDATA%\CommPanther\auth\token.json` |

Логи структурированные (JSON); токены и пароли редактируются.

## 10. Частые проблемы

**«Нужна авторизация Google»** — выполните `scripts\google_login.py`.

**«Сервис не запустился за 10 секунд»** — проверьте log-файл и что
`commpanther` установлен (`pip install -e .`).

**Окно не открывается** — проверьте Tkinter:
`scripts\check_environment.py`; при необходимости переустановите Python
с компонентом tcl/tk.

**Настройки не сохраняются** — проверьте права на
`%LOCALAPPDATA%\CommPanther`.

**Порт/сервис занят** — удалите устаревший
`runtime\service.lock` при остановленном сервисе.

## 11. Тесты

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Ожидается **98 passed**. GUI-тесты автоматически пропускаются, если нет
графической среды.

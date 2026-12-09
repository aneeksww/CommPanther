"""Общие константы приложения: значения по умолчанию, пределы и тексты.

Здесь собраны значения, которые зафиксированы на этапе 0 и используются
интерфейсом, валидацией настроек и Calendar-клиентом.
"""

from __future__ import annotations

APP_NAME = "CommPanther"
APP_VERSION = "0.3.0"

# ---------------------------------------------------------------------------
# Хранение настроек
# ---------------------------------------------------------------------------
CONFIG_DIR_NAME = "CommPanther"
CONFIG_FILE_NAME = "settings.json"

# ---------------------------------------------------------------------------
# Интервал автоматической проверки почты
# ---------------------------------------------------------------------------
DEFAULT_CHECK_INTERVAL_MINUTES = 15
MIN_CHECK_INTERVAL_MINUTES = 1
MAX_CHECK_INTERVAL_MINUTES = 24 * 60

# ---------------------------------------------------------------------------
# Google Calendar и напоминания
# ---------------------------------------------------------------------------
DEFAULT_CALENDAR_ENABLED = True
DEFAULT_REMINDERS_COUNT = 2

# 0 — напоминания отключены. Google Calendar разрешает не более 5
# пользовательских напоминаний на событие.
MIN_REMINDERS_COUNT = 0
MAX_REMINDERS_COUNT = 5

# Смещения напоминаний в минутах до начала события. Первые N значений
# используются, если пользователь выбрал N напоминаний.
REMINDER_MINUTES: tuple[int, ...] = (10, 60, 24 * 60, 2 * 24 * 60, 7 * 24 * 60)
REMINDER_CHOICES: tuple[int, ...] = tuple(range(MIN_REMINDERS_COUNT, MAX_REMINDERS_COUNT + 1))

DEFAULT_EVENT_DURATION_MINUTES = 30

# ---------------------------------------------------------------------------
# Тексты интерфейса
# ---------------------------------------------------------------------------
UI_TITLE = APP_NAME
UI_SUBTITLE = "Обработка писем Gmail с помощью ИИ"

STATUS_STOPPED = "Остановлен"
STATUS_RUNNING = "Работает"
STATUS_PROCESSING = "Обрабатывает письма"
STATUS_ERROR = "Ошибка"

BUTTON_START = "Запустить сервис"
BUTTON_STOP = "Остановить сервис"
BUTTON_PROCESS_NOW = "Обработать сейчас"
BUTTON_SAVE_SETTINGS = "Сохранить настройки"
BUTTON_RESET_SETTINGS = "Сбросить настройки"

LABEL_LAST_PROCESSING = "Последняя обработка"
LABEL_NEVER = "ещё не выполнялась"
LABEL_INTERVAL = "Интервал проверки почты, мин"
LABEL_INTERVAL_HINT = f"От {MIN_CHECK_INTERVAL_MINUTES} до {MAX_CHECK_INTERVAL_MINUTES} минут"
LABEL_CALENDAR = "Добавлять события в Google Calendar"
LABEL_REMINDERS = "Количество напоминаний"
LABEL_REMINDERS_HINT = (
    f"От {MIN_REMINDERS_COUNT} до {MAX_REMINDERS_COUNT}; "
    "0 — без напоминаний"
)
LABEL_SETTINGS = "Настройки"
LABEL_SERVICE_STATUS = "Статус сервиса"
LABEL_MESSAGES = "Сообщения"

# ---------------------------------------------------------------------------
# Сообщения об ошибках и результатах
# ---------------------------------------------------------------------------
ERR_INTERVAL_REQUIRED = "Укажите интервал проверки почты."
ERR_INTERVAL_NOT_NUMBER = "Интервал проверки должен быть целым числом минут."
ERR_INTERVAL_POSITIVE = "Интервал проверки должен быть больше нуля."
ERR_INTERVAL_TOO_LARGE = (
    f"Интервал проверки не может превышать {MAX_CHECK_INTERVAL_MINUTES} минут (24 часа)."
)
ERR_REMINDERS_NOT_NUMBER = "Количество напоминаний должно быть целым числом."
ERR_REMINDERS_RANGE = (
    f"Количество напоминаний должно быть от {MIN_REMINDERS_COUNT} "
    f"до {MAX_REMINDERS_COUNT}."
)
ERR_CALENDAR_FLAG = "Настройка Google Calendar должна быть включена или выключена."
ERR_SETTINGS_FORMAT = "Файл настроек имеет неверный формат."
ERR_SETTINGS_READ = "Не удалось прочитать файл настроек."
ERR_SETTINGS_WRITE = "Не удалось сохранить настройки."
ERR_SETTINGS_LOADED_DEFAULTS = (
    "Не удалось загрузить настройки. Использованы значения по умолчанию."
)
ERR_SETTINGS_SAVED = "Настройки сохранены."

INFO_SETTINGS_RESET = "Восстановлены значения по умолчанию. Нажмите «Сохранить настройки»."
INFO_SERVICE_STARTED = "Сервис запущен в тестовом режиме."
INFO_SERVICE_STOPPED = "Сервис остановлен."
INFO_PROCESSING = "Обработка писем..."
INFO_PROCESSED = "Обработка завершена: обработано 1 письмо."
HINT_START_SERVICE_FIRST = "Сначала запустите сервис."

# ---------------------------------------------------------------------------
# Доменная обработка писем
# ---------------------------------------------------------------------------
ERR_EMAIL_ID = "Идентификатор письма не может быть пустым."
ERR_ANALYSIS_FAILED = "Не удалось проанализировать письмо."
ERR_PROCESSING_FAILED = "Не удалось обработать письмо."
INFO_DEADLINE_NOT_ACTIONABLE = (
    "Дедлайн не найден или не подтверждён — событие в Google Calendar не создаётся."
)
INFO_CALENDAR_EVENT_CREATED = "Событие создано в Google Calendar."

ERR_CALENDAR_DISABLED = "Google Calendar отключён в настройках — событие не создаётся."
ERR_DEADLINE_UNCONFIRMED = (
    "Дедлайн не подтверждён — событие в Google Calendar не создаётся."
)
ERR_DEADLINE_REQUIRED = "Для создания события нужен дедлайн."
ERR_EVENT_SUMMARY = "Название события не может быть пустым."
ERR_EVENT_TIME = "Время окончания события должно быть позже времени начала."
ERR_EVENT_DURATION = "Длительность события должна быть больше нуля."
ERR_CALENDAR_API = "Не удалось создать событие в Google Calendar."
ERR_CALENDAR_READ = "Не удалось проверить существующее событие Google Calendar."
ERR_CALENDAR_EMPTY_RESPONSE = "Google Calendar не вернул идентификатор события."
ERR_GOOGLE_LIBS_MISSING = (
    "Библиотеки Google API не установлены. Установите extra-зависимость «calendar»."
)
ERR_CREDENTIALS_MISSING = "Авторизация Google не настроена."

# ---------------------------------------------------------------------------
# Логирование
# ---------------------------------------------------------------------------
LOG_DIR_NAME = "logs"
LOG_FILE_NAME = "commpanther.log"
LOG_MAX_BYTES = 1_000_000
LOG_BACKUP_COUNT = 3

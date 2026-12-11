STATE_STOPPED = "stopped"
STATE_STARTING = "starting"
STATE_IDLE = "idle"
STATE_PROCESSING = "processing"
STATE_STOPPING = "stopping"
STATE_ERROR = "error"

CAT_URGENT = "urgent"
CAT_IMPORTANT = "important"
CAT_LATER = "later"
CAT_NO_ACTION = "no_action"

DEADLINE_CONFIRMED = "confirmed"
DEADLINE_UNCLEAR = "unclear"
DEADLINE_ABSENT = "absent"

METHOD_PING = "ping"
METHOD_GET_STATUS = "get_status"
METHOD_START = "start"
METHOD_STOP = "stop"
METHOD_PROCESS_NOW = "process_now"
METHOD_UPDATE_SETTINGS = "update_settings"

CONFIG_DIR_NAME = "CommPanther"
CONFIG_FILE_NAME = "settings.json"
LOG_DIR_NAME = "logs"
LOG_FILE_NAME = "commpanther.log"
LOG_MAX_BYTES = 1_000_000
LOG_BACKUP_COUNT = 3

DEFAULT_CHECK_INTERVAL_MINUTES = 15
DEFAULT_CALENDAR_ENABLED = False
DEFAULT_REMINDERS_COUNT = 2
MIN_CHECK_INTERVAL_MINUTES = 1
MAX_CHECK_INTERVAL_MINUTES = 1440
MIN_REMINDERS_COUNT = 0
MAX_REMINDERS_COUNT = 5

ERR_INTERVAL_REQUIRED = "Укажите интервал проверки почты."
ERR_INTERVAL_NOT_NUMBER = "Интервал проверки должен быть целым числом минут."
ERR_INTERVAL_POSITIVE = "Интервал проверки должен быть больше нуля."
ERR_INTERVAL_TOO_LARGE = "Интервал проверки не может превышать 1440 минут (24 часа)."
ERR_REMINDERS_NOT_NUMBER = "Количество напоминаний должно быть целым числом."
ERR_REMINDERS_RANGE = "Количество напоминаний должно быть от 0 до 5."
ERR_CALENDAR_FLAG = "Настройка Google Calendar должна быть включена или выключена."
ERR_SETTINGS_FORMAT = "Файл настроек имеет неверный формат."
ERR_SETTINGS_READ = "Не удалось прочитать файл настроек."
ERR_SETTINGS_WRITE = "Не удалось сохранить настройки."
ERR_SETTINGS_LOADED_DEFAULTS = "Не удалось загрузить настройки. Использованы значения по умолчанию."
ERR_SETTINGS_SAVED = "Настройки сохранены."

ERR_CALENDAR_DISABLED = "Google Calendar отключён в настройках — событие не создаётся."
ERR_DEADLINE_UNCONFIRMED = "Дедлайн не подтверждён — событие в Google Calendar не создаётся."
ERR_DEADLINE_REQUIRED = "Для создания события нужен дедлайн."
ERR_EVENT_SUMMARY = "Название события не может быть пустым."
ERR_EVENT_TIME = "Время окончания события должно быть позже времени начала."
ERR_EVENT_DURATION = "Длительность события должна быть больше нуля."
ERR_CALENDAR_API = "Не удалось создать событие в Google Calendar."
ERR_CALENDAR_READ = "Не удалось проверить существующее событие Google Calendar."
ERR_CALENDAR_EMPTY_RESPONSE = "Google Calendar не вернул идентификатор события."
ERR_GOOGLE_LIBS_MISSING = "Библиотеки Google API не установлены."
ERR_CREDENTIALS_MISSING = "Авторизация Google не настроена."

ERR_EMAIL_ID = "Идентификатор письма не может быть пустым."
ERR_ANALYSIS_FAILED = "Не удалось проанализировать письмо."
ERR_PROCESSING_FAILED = "Не удалось обработать письмо."

INFO_SERVICE_STARTED = "Сервис запущен."
INFO_SERVICE_STOPPED = "Сервис остановлен."
INFO_PROCESSING = "Обработка писем..."
INFO_PROCESSED = "Обработка завершена."
INFO_DEADLINE_NOT_ACTIONABLE = "Дедлайн не найден или не подтверждён — событие не создаётся."
INFO_CALENDAR_EVENT_CREATED = "Событие создано в Google Calendar."
INFO_SETTINGS_RESET = "Восстановлены значения по умолчанию."
HINT_START_SERVICE_FIRST = "Сначала запустите сервис."

# ---------------------------------------------------------------------------
# Интерфейс (Developer N)
# ---------------------------------------------------------------------------
APP_NAME = "CommPanther"
APP_VERSION = "0.4.0"

UI_TITLE = APP_NAME
UI_SUBTITLE = "Обработка писем Gmail с помощью ИИ"

# Человекочитаемые подписи состояний (state из get_status остаётся машинным).
STATUS_STOPPED = "Остановлен"
STATUS_STARTING = "Запускается"
STATUS_RUNNING = "Работает"
STATUS_PROCESSING = "Обрабатывает письма"
STATUS_STOPPING = "Останавливается"
STATUS_ERROR = "Ошибка"
LABEL_NEEDS_AUTH = "Нужна авторизация Google"

BUTTON_START = "Запустить сервис"
BUTTON_STOP = "Остановить сервис"
BUTTON_PROCESS_NOW = "Обработать сейчас"
BUTTON_SAVE_SETTINGS = "Сохранить настройки"
BUTTON_RESET_SETTINGS = "Сбросить настройки"

LABEL_LAST_PROCESSING = "Последняя обработка"
LABEL_NEVER = "ещё не выполнялась"
LABEL_INTERVAL = "Интервал проверки почты, мин"
LABEL_INTERVAL_HINT = (
    f"От {MIN_CHECK_INTERVAL_MINUTES} до {MAX_CHECK_INTERVAL_MINUTES} минут"
)
LABEL_CALENDAR = "Добавлять события в Google Calendar"
LABEL_REMINDERS = "Количество напоминаний"
LABEL_REMINDERS_HINT = (
    f"От {MIN_REMINDERS_COUNT} до {MAX_REMINDERS_COUNT}; "
    "0 — без напоминаний"
)
LABEL_SETTINGS = "Настройки"
LABEL_SERVICE_STATUS = "Статус сервиса"
LABEL_MESSAGES = "Сообщения"

# Смещения напоминаний в минутах до начала события (Google Calendar
# разрешает не более 5 пользовательских напоминаний на событие).
REMINDER_MINUTES: tuple[int, ...] = (10, 60, 1440, 2880, 10080)
REMINDER_CHOICES: tuple[int, ...] = tuple(
    range(MIN_REMINDERS_COUNT, MAX_REMINDERS_COUNT + 1)
)
DEFAULT_EVENT_DURATION_MINUTES = 30


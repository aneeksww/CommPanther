class AppError(Exception):
    def __init__(self, code, user_message, retryable=False, details=None):
        self.code = code
        self.user_message = user_message
        self.retryable = retryable
        self.details = details or {}
        super().__init__(user_message)


CommPantherError = AppError


class ConfigError(AppError):
    def __init__(self, message, user_message=None, code="CONFIG_ERROR", retryable=False, details=None):
        super().__init__(code, user_message or message, retryable, details)
        self.message = message


class ConfigValidationError(ConfigError):
    def __init__(self, errors, user_message=None):
        self.errors = dict(errors)
        summary = user_message or "Некорректные значения настроек."
        super().__init__(summary, code="CONFIG_VALIDATION_ERROR", details={"fields": self.errors})


class SettingsStorageError(ConfigError):
    def __init__(self, message, user_message=None, retryable=False, details=None):
        super().__init__(
            message,
            user_message=user_message,
            code="SETTINGS_STORAGE_ERROR",
            retryable=retryable,
            details=details,
        )


class CalendarError(AppError):
    def __init__(self, message, user_message=None, code="CALENDAR_ERROR", retryable=False, details=None):
        super().__init__(code, user_message or message, retryable, details)
        self.message = message


class CalendarValidationError(CalendarError):
    def __init__(self, message, user_message=None, details=None):
        super().__init__(message, user_message=user_message, code="CALENDAR_VALIDATION_ERROR", details=details)


class CalendarSkipped(CalendarError):
    def __init__(self, message, user_message=None, details=None):
        super().__init__(message, user_message=user_message, code="CALENDAR_SKIPPED", details=details)


class CalendarAPIError(CalendarError):
    def __init__(self, message, user_message=None, retryable=True, details=None):
        super().__init__(message, user_message=user_message, code="CALENDAR_API_ERROR", retryable=retryable, details=details)


class CalendarAuthError(CalendarError):
    def __init__(self, message, user_message=None, details=None):
        super().__init__(message, user_message=user_message, code="CALENDAR_AUTH_ERROR", details=details)
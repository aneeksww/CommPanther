from dataclasses import asdict, dataclass


@dataclass
class ServiceStatus:
    state: str = "stopped"
    pid: int = 0
    started_at: str = ""
    last_run_at: str = ""
    next_run_at: str = ""
    last_error: str | None = None
    needs_auth: bool = False
    processed_count: int = 0
    interval_minutes: int = 15
    calendar_enabled: bool = False
    reminders_count: int = 2

    def to_dict(self):
        return asdict(self)
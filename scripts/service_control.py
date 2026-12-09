import sys

from commpanther.errors import AppError
from commpanther.ui.ipc_client import IPCClient


HELP_TEXT = """
\\help
Команды:
    python scripts/service_control.py ping
    python scripts/service_control.py status
    python scripts/service_control.py process_now
    python scripts/service_control.py start
    python scripts/service_control.py stop
    python scripts/service_control.py settings --interval 30 --calendar true --reminders 2
"""


def build_params(argv):
    params = {}
    if "--interval" in argv:
        params["interval_minutes"] = int(argv[argv.index("--interval") + 1])
    if "--calendar" in argv:
        params["calendar_enabled"] = argv[argv.index("--calendar") + 1].lower() == "true"
    if "--reminders" in argv:
        params["reminders_count"] = int(argv[argv.index("--reminders") + 1])
    return params


def main():
    print(HELP_TEXT)

    if len(sys.argv) < 2 or sys.argv[1] in {"--help", "help"}:
        return

    command = sys.argv[1]
    methods = {
        "ping": "ping",
        "status": "get_status",
        "process_now": "process_now",
        "start": "start",
        "stop": "stop",
        "settings": "update_settings",
    }

    if command not in methods:
        print(f"Неизвестная команда: {command}")
        return

    try:
        client = IPCClient()
        result = client.call(methods[command], build_params(sys.argv))
        print(result)
    except AppError as exc:
        print(f"Ошибка: {exc.user_message}")
        print(f"Код ошибки: {exc.code}")


if __name__ == "__main__":
    main()
import subprocess
import sys
import time

from commpanther.service.ipc_server import is_service_alive, read_lock


HELP_TEXT = """
\\help
Команда:
    python scripts/start_service.py

Что делает:
    Запускает фоновый сервис отдельным процессом.
    Закрой это окно — сервис продолжит работать.
"""


def main():
    print(HELP_TEXT)

    if len(sys.argv) > 1 and sys.argv[1] in {"--help", "help"}:
        return

    if is_service_alive(read_lock()):
        print("Сервис уже запущен.")
        return

    flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    subprocess.Popen(
        [sys.executable, "-m", "commpanther.service"],
        creationflags=flags,
        close_fds=True,
    )

    for _ in range(20):
        time.sleep(0.5)
        if is_service_alive(read_lock()):
            print("Сервис запущен отдельным процессом.")
            return

    print("Сервис не ответил за 10 секунд. Проверь логи.")


if __name__ == "__main__":
    main()
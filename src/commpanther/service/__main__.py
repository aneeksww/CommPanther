import sys

from commpanther.service.daemon import Daemon


HELP_TEXT = """
\\help
Команда:
    python -m commpanther.service

Что делает:
    Запускает фоновый сервис CommPanther.
    Управляется через scripts/service_control.py.
"""


def main():
    if len(sys.argv) > 1 and sys.argv[1] in {"--help", "help"}:
        print(HELP_TEXT)
        return
    Daemon().run()


if __name__ == "__main__":
    main()
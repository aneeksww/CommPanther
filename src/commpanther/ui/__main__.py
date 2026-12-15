import sys

from commpanther.ui.app import main

if len(sys.argv) > 1 and sys.argv[1] in {"--help", "help"}:
    print("\\help\nЗапуск UI: python -m commpanther.ui")
else:
    raise SystemExit(main())
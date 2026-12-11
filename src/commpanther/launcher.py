import os
import subprocess
import sys
from pathlib import Path


def launch_service_process():
    if getattr(sys, "frozen", False):
        service_exe = Path(sys.executable).parent / "CommPantherService.exe"
        cmd = [str(service_exe)]
    else:
        cmd = [sys.executable, "-m", "commpanther.service"]

    flags = 0
    if os.name == "nt":
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP

    return subprocess.Popen(cmd, creationflags=flags, close_fds=True)
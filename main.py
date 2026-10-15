"""Start KAIRA: camera + face recognition in a child process, voice core and UI here."""
import subprocess
import sys
from pathlib import Path

from kaira_core import KAIRACore
from kaira_ui import KAIRAUI


def main():
    root = Path(__file__).parent
    camera = subprocess.Popen([sys.executable, str(root / "camera.py")], cwd=root)
    core = KAIRACore()
    try:
        core.start()
        KAIRAUI(core).run()
    finally:
        core.stop()
        camera.terminate()


if __name__ == "__main__":
    main()

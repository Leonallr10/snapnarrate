"""
SnapNarrate — Entry Point
Starts the hotkey listener and the Qt application event loop.
Press Ctrl+Shift+Q to trigger a capture. Ctrl+C to exit.
"""

import sys
import signal
import logging

from dotenv import load_dotenv
from PySide6.QtWidgets import QApplication

from core.orchestrator import Orchestrator

# ─── Bootstrap ────────────────────────────────────────────────────────────────
load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("snapnarrate")


def main() -> None:
    app = QApplication(sys.argv)
    # Prevent Qt from quitting when all windows are hidden (tray-only mode)
    app.setQuitOnLastWindowClosed(False)

    orchestrator = Orchestrator()
    orchestrator.start()

    # Allow Ctrl+C in the terminal to exit cleanly
    signal.signal(signal.SIGINT, lambda *_: app.quit())

    # Pulse the Python interpreter every 200 ms so SIGINT is processed
    from PySide6.QtCore import QTimer
    pulse = QTimer()
    pulse.start(200)
    pulse.timeout.connect(lambda: None)

    log.info("SnapNarrate started — listening for hotkey Ctrl+Shift+Q")
    print("listening for hotkey  (Ctrl+C to quit)")

    try:
        sys.exit(app.exec())
    except KeyboardInterrupt:
        pass
    finally:
        orchestrator.stop()
        log.info("SnapNarrate stopped.")


if __name__ == "__main__":
    main()

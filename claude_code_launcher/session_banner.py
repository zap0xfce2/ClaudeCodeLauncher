"""Vollbild-Banner der aktiven Session (Python-Port von banner.sh), läuft außerhalb von curses."""

import os
import select
import shutil
import signal
import subprocess
import sys
import termios
import tty
from collections.abc import Callable

from claude_code_launcher.constants import (
    ANSI_HIDE_CURSOR,
    ANSI_SHOW_CURSOR,
    BANNER_SHELL_KEY,
    CLEAR_BINARY,
    ESC_SEQUENCE_READ_SIZE,
    ESC_SEQUENCE_TIMEOUT,
    FIGLET_BINARY,
    KEY_ESC,
    LOLCAT_BINARY,
)


def _banner_top_offset(rows: int, art_height: int) -> int:
    """Leerzeilen über dem Banner für vertikale Zentrierung, nie negativ."""
    return max(0, (rows - art_height) // 2)


def _render_art(name: str, cols: int) -> str:
    """figlet-ASCII-Art des Namens; ohne figlet nur zentrierter Klartext."""
    try:
        result = subprocess.run(
            # "--" verhindert, dass ein Name mit führendem "-" als figlet-Option gilt
            [FIGLET_BINARY, "-c", "-w", str(cols), "--", name],
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return name.center(cols)
    return result.stdout.rstrip("\n")


def _print_colored(text: str) -> None:
    """Gibt text via lolcat aus; ohne lolcat ungefärbt."""
    try:
        subprocess.run([LOLCAT_BINARY], input=text, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        print(text)


def _has_pending_input(fd: int) -> bool:
    readable, _, _ = select.select([fd], [], [], ESC_SEQUENCE_TIMEOUT)
    return bool(readable)


def _wait_for_dismiss(redraw: Callable[[], None]) -> bool:
    """Blockiert bis ESC, Ctrl+C oder BANNER_SHELL_KEY; True = Shell angefordert.
    Escape-Sequenzen (z. B. Pfeiltasten) werden verworfen, Fenstergrößen-Änderungen rufen redraw."""
    if not sys.stdin.isatty():
        return False
    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)
    # os.read wird nach dem Handler automatisch fortgesetzt (PEP 475), der Banner bleibt aktiv
    old_winch_handler = signal.signal(signal.SIGWINCH, lambda signum, frame: redraw())
    try:
        tty.setcbreak(fd)
        while True:
            key = os.read(fd, 1)
            if key == BANNER_SHELL_KEY.encode():
                return True
            if key != bytes([KEY_ESC]):
                continue
            if not _has_pending_input(fd):
                return False
            while _has_pending_input(fd):
                os.read(fd, ESC_SEQUENCE_READ_SIZE)
    except KeyboardInterrupt:
        # Ctrl+C schließt nur den Banner, nicht den ganzen Launcher
        return False
    finally:
        signal.signal(signal.SIGWINCH, old_winch_handler)
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)


def _draw_banner(name: str) -> None:
    """Zeichnet name zentriert für die aktuelle Terminalgröße."""
    subprocess.run([CLEAR_BINARY], check=False)
    size = shutil.get_terminal_size()
    art = _render_art(name, size.columns)
    print("\n" * _banner_top_offset(size.lines, art.count("\n") + 1), end="")
    _print_colored(art)
    # Erst nach lolcat, da lolcat den Cursor wieder einblendet
    print(ANSI_HIDE_CURSOR, end="", flush=True)


def show_session_banner(name: str) -> bool:
    """Zeigt name als zentriertes Vollbild-Banner bis ESC/Ctrl+C/BANNER_SHELL_KEY; True = Shell angefordert."""
    try:
        _draw_banner(name)
        return _wait_for_dismiss(lambda: _draw_banner(name))
    finally:
        print(ANSI_SHOW_CURSOR, end="", flush=True)
        subprocess.run([CLEAR_BINARY], check=False)

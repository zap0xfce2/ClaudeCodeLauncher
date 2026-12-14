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
    BANNER_FILL_CHAR,
    BANNER_FONTS_WIDEST_FIRST,
    BANNER_KEY_ACTIONS,
    BANNER_UNWRAPPED_WIDTH,
    CLEAR_BINARY,
    ESC_SEQUENCE_READ_SIZE,
    ESC_SEQUENCE_TIMEOUT,
    FIGLET_STROKE_CHAR,
    KEY_ESC,
    LOLCAT_BINARY,
    WAKEUP_DRAIN_SIZE,
)


def _banner_top_offset(rows: int, art_height: int) -> int:
    """Leerzeilen über dem Banner für vertikale Zentrierung, nie negativ."""
    return max(0, (rows - art_height) // 2)


def _render_with(binary: str, font: str, name: str) -> str | None:
    """Ungebrochene toilet/figlet-Art des Namens ohne Leerzeilen drumherum; None ohne Binary oder Font."""
    try:
        result = subprocess.run(
            # "--" verhindert, dass ein Name mit führendem "-" als Option gilt (toilet und figlet)
            [binary, "-f", font, "-w", str(BANNER_UNWRAPPED_WIDTH), "--", name],
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    # Die Fonts haben Leerzeilen über und unter den Buchstaben, die die vertikale Zentrierung verschieben
    return "\n".join(line.rstrip() for line in result.stdout.splitlines()).strip("\n")


def _center_block(art: str, cols: int) -> str:
    """Rückt alle Zeilen gleich weit ein, damit die Buchstaben untereinander ausgerichtet bleiben."""
    padding = " " * ((cols - _art_width(art)) // 2)
    return "\n".join(padding + line for line in art.split("\n"))


def _art_width(art: str) -> int:
    return max(len(line) for line in art.split("\n"))


def _render_art(name: str, cols: int) -> str:
    """Name im größten Block-Font, der in cols passt; sonst zentrierter Klartext."""
    for binary, font in BANNER_FONTS_WIDEST_FIRST:
        art = _render_with(binary, font, name)
        if art is not None and _art_width(art) <= cols:
            return _center_block(art, cols).replace(FIGLET_STROKE_CHAR, BANNER_FILL_CHAR)
    return name.center(cols)


def _print_colored(text: str) -> None:
    """Gibt text via lolcat aus; ohne lolcat ungefärbt."""
    try:
        subprocess.run([LOLCAT_BINARY], input=text, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        print(text)


def _has_pending_input(fd: int) -> bool:
    readable, _, _ = select.select([fd], [], [], ESC_SEQUENCE_TIMEOUT)
    return bool(readable)


def _read_key_or_resize(fd: int, wakeup_fd: int) -> bytes | None:
    """Nächstes Byte von fd; None, wenn stattdessen ein SIGWINCH eingetroffen ist."""
    readable, _, _ = select.select([fd, wakeup_fd], [], [])
    if wakeup_fd in readable:
        # Ein Resize schickt oft mehrere SIGWINCH, alle zusammen ergeben ein Neuzeichnen
        os.read(wakeup_fd, WAKEUP_DRAIN_SIZE)
        return None
    return os.read(fd, 1)


def _wait_for_dismiss(redraw: Callable[[], None]) -> str | None:
    """Blockiert bis ESC, Ctrl+C (beide None) oder eine Taste aus BANNER_KEY_ACTIONS (wird zurückgegeben).
    Escape-Sequenzen (z. B. Pfeiltasten) werden verworfen, Fenstergrößen-Änderungen rufen redraw."""
    if not sys.stdin.isatty():
        return None
    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)
    # Neuzeichnen nur in der Schleife: im Handler würde es ein laufendes lolcat unterbrechen (doppelter Text)
    wakeup_read, wakeup_write = os.pipe()
    os.set_blocking(wakeup_read, False)
    os.set_blocking(wakeup_write, False)
    old_wakeup_fd = signal.set_wakeup_fd(wakeup_write)
    old_winch_handler = signal.signal(signal.SIGWINCH, lambda signum, frame: None)
    try:
        tty.setcbreak(fd)
        while True:
            key = _read_key_or_resize(fd, wakeup_read)
            if key is None:
                redraw()
                continue
            if key.decode(errors="ignore") in BANNER_KEY_ACTIONS:
                return key.decode()
            if key != bytes([KEY_ESC]):
                continue
            if not _has_pending_input(fd):
                return None
            while _has_pending_input(fd):
                os.read(fd, ESC_SEQUENCE_READ_SIZE)
    except KeyboardInterrupt:
        # Ctrl+C schließt nur den Banner, nicht den ganzen Launcher
        return None
    finally:
        signal.signal(signal.SIGWINCH, old_winch_handler)
        signal.set_wakeup_fd(old_wakeup_fd)
        os.close(wakeup_read)
        os.close(wakeup_write)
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


def show_session_banner(name: str) -> str | None:
    """Zeigt name als zentriertes Vollbild-Banner bis ESC/Ctrl+C (None) oder eine BANNER_KEY_ACTIONS-Taste."""
    try:
        _draw_banner(name)
        return _wait_for_dismiss(lambda: _draw_banner(name))
    finally:
        print(ANSI_SHOW_CURSOR, end="", flush=True)
        subprocess.run([CLEAR_BINARY], check=False)

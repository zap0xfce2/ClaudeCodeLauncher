import os
import signal
import subprocess
import sys

from claude_code_launcher import session_banner
from claude_code_launcher.session_banner import _banner_top_offset, _render_art


def test_banner_top_offset_centers_vertically():
    assert _banner_top_offset(24, 6) == 9


def test_banner_top_offset_never_negative():
    assert _banner_top_offset(4, 10) == 0


def test_render_art_passes_name_after_option_terminator(monkeypatch):
    calls: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, stdout="art\n")

    monkeypatch.setattr(subprocess, "run", fake_run)
    _render_art("-v", 80)
    assert calls[0][-2:] == ["--", "-v"]


def test_render_art_fills_letters_with_blocks(monkeypatch):
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda cmd, **kwargs: subprocess.CompletedProcess(cmd, 0, stdout="## #\n"),
    )
    assert _render_art("x", 4) == "██ █"


def _fake_figlet_by_font(art_by_font: dict[str, str]):
    def fake_run(cmd, **kwargs):
        font = cmd[cmd.index("-f") + 1]
        return subprocess.CompletedProcess(cmd, 0, stdout=art_by_font[font] + "\n")

    return fake_run


def test_render_art_falls_back_to_narrower_font(monkeypatch):
    monkeypatch.setattr(
        session_banner, "FIGLET_FONTS_WIDEST_FIRST", ("wide", "narrow")
    )
    monkeypatch.setattr(
        subprocess, "run", _fake_figlet_by_font({"wide": "######", "narrow": "##"})
    )
    assert _render_art("x", 4) == " ██"


def test_render_art_falls_back_to_plain_text_when_no_font_fits(monkeypatch):
    monkeypatch.setattr(session_banner, "FIGLET_FONTS_WIDEST_FIRST", ("wide",))
    monkeypatch.setattr(subprocess, "run", _fake_figlet_by_font({"wide": "######"}))
    assert _render_art("x", 3) == " x "


class _FakeStdin:
    def __init__(self, is_tty: bool) -> None:
        self._is_tty = is_tty

    def isatty(self) -> bool:
        return self._is_tty

    def fileno(self) -> int:
        return 0


def _no_redraw() -> None:
    pass


def _interrupting_read(fd: int, size: int) -> bytes:
    raise KeyboardInterrupt


def test_wait_for_dismiss_returns_without_tty(monkeypatch):
    monkeypatch.setattr(sys, "stdin", _FakeStdin(is_tty=False))
    assert session_banner._wait_for_dismiss(_no_redraw) is None


def test_wait_for_dismiss_treats_ctrl_c_as_escape(monkeypatch):
    monkeypatch.setattr(sys, "stdin", _FakeStdin(is_tty=True))
    monkeypatch.setattr(session_banner.termios, "tcgetattr", lambda fd: [])
    monkeypatch.setattr(session_banner.termios, "tcsetattr", lambda fd, when, attrs: None)
    monkeypatch.setattr(session_banner.tty, "setcbreak", lambda fd: None)
    monkeypatch.setattr(session_banner.os, "read", _interrupting_read)
    assert session_banner._wait_for_dismiss(_no_redraw) is None


def test_wait_for_dismiss_requests_shell_on_shell_key(monkeypatch):
    monkeypatch.setattr(sys, "stdin", _FakeStdin(is_tty=True))
    monkeypatch.setattr(session_banner.termios, "tcgetattr", lambda fd: [])
    monkeypatch.setattr(session_banner.termios, "tcsetattr", lambda fd, when, attrs: None)
    monkeypatch.setattr(session_banner.tty, "setcbreak", lambda fd: None)
    monkeypatch.setattr(session_banner.os, "read", lambda fd, size: b"t")
    assert session_banner._wait_for_dismiss(_no_redraw) == "t"


def test_wait_for_dismiss_requests_export_on_export_key(monkeypatch):
    monkeypatch.setattr(sys, "stdin", _FakeStdin(is_tty=True))
    monkeypatch.setattr(session_banner.termios, "tcgetattr", lambda fd: [])
    monkeypatch.setattr(session_banner.termios, "tcsetattr", lambda fd, when, attrs: None)
    monkeypatch.setattr(session_banner.tty, "setcbreak", lambda fd: None)
    monkeypatch.setattr(session_banner.os, "read", lambda fd, size: b"e")
    assert session_banner._wait_for_dismiss(_no_redraw) == "e"


def _resize_then_shell_key(fd: int, size: int) -> bytes:
    os.kill(os.getpid(), signal.SIGWINCH)
    return b"t"


def test_wait_for_dismiss_redraws_on_terminal_resize(monkeypatch):
    redraws: list[None] = []
    monkeypatch.setattr(sys, "stdin", _FakeStdin(is_tty=True))
    monkeypatch.setattr(session_banner.termios, "tcgetattr", lambda fd: [])
    monkeypatch.setattr(session_banner.termios, "tcsetattr", lambda fd, when, attrs: None)
    monkeypatch.setattr(session_banner.tty, "setcbreak", lambda fd: None)
    monkeypatch.setattr(session_banner.os, "read", _resize_then_shell_key)
    session_banner._wait_for_dismiss(lambda: redraws.append(None))
    assert len(redraws) == 1

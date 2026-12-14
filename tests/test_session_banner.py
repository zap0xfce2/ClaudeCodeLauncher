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


def test_render_art_trims_blank_lines_around_art(monkeypatch):
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda cmd, **kwargs: subprocess.CompletedProcess(
            cmd, 0, stdout="    \n▄▄  \n    \n"
        ),
    )
    assert _render_art("x", 2) == "▄▄"


def _fake_renderer(art_by_binary_and_font: dict[tuple[str, str], str]):
    """Simuliert toilet/figlet; fehlende (Binary, Font)-Paare verhalten sich wie nicht installiert."""

    def fake_run(cmd, **kwargs):
        art = art_by_binary_and_font.get((cmd[0], cmd[cmd.index("-f") + 1]))
        if art is None:
            raise FileNotFoundError(cmd[0])
        return subprocess.CompletedProcess(cmd, 0, stdout=art + "\n")

    return fake_run


def test_render_art_falls_back_to_narrower_font(monkeypatch):
    monkeypatch.setattr(
        session_banner,
        "BANNER_FONTS_WIDEST_FIRST",
        (("toilet", "wide"), ("toilet", "narrow")),
    )
    monkeypatch.setattr(
        subprocess,
        "run",
        _fake_renderer({("toilet", "wide"): "▄▄▄▄▄▄", ("toilet", "narrow"): "▄▄"}),
    )
    assert _render_art("x", 4) == " ▄▄"


def test_render_art_falls_back_to_figlet_without_toilet(monkeypatch):
    monkeypatch.setattr(
        session_banner,
        "BANNER_FONTS_WIDEST_FIRST",
        (("toilet", "block"), ("figlet", "hash")),
    )
    monkeypatch.setattr(subprocess, "run", _fake_renderer({("figlet", "hash"): "##"}))
    assert _render_art("x", 2) == "██"


def test_render_art_falls_back_to_plain_text_when_no_font_fits(monkeypatch):
    monkeypatch.setattr(
        session_banner, "BANNER_FONTS_WIDEST_FIRST", (("toilet", "wide"),)
    )
    monkeypatch.setattr(subprocess, "run", _fake_renderer({("toilet", "wide"): "▄▄▄▄▄▄"}))
    assert _render_art("x", 3) == " x "


class _FakeStdin:
    """TTY-Attrappe auf einer Pipe mit pending_input, damit select sofort zurückkehrt."""

    def __init__(self, is_tty: bool, pending_input: bytes = b"x") -> None:
        self._is_tty = is_tty
        self._read_fd, write_fd = os.pipe()
        os.write(write_fd, pending_input)
        os.close(write_fd)

    def isatty(self) -> bool:
        return self._is_tty

    def fileno(self) -> int:
        return self._read_fd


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


def _send_resize_signal(fd: int) -> None:
    os.kill(os.getpid(), signal.SIGWINCH)


def _patch_tty_with_resize(monkeypatch) -> None:
    monkeypatch.setattr(sys, "stdin", _FakeStdin(is_tty=True, pending_input=b"t"))
    monkeypatch.setattr(session_banner.termios, "tcgetattr", lambda fd: [])
    monkeypatch.setattr(session_banner.termios, "tcsetattr", lambda fd, when, attrs: None)
    monkeypatch.setattr(session_banner.tty, "setcbreak", _send_resize_signal)


def test_wait_for_dismiss_redraws_on_terminal_resize(monkeypatch):
    redraws: list[None] = []
    _patch_tty_with_resize(monkeypatch)
    session_banner._wait_for_dismiss(lambda: redraws.append(None))
    assert len(redraws) == 1


class _ResizingRedraw:
    """Löst beim ersten Neuzeichnen selbst ein SIGWINCH aus und merkt sich die Verschachtelungstiefe."""

    def __init__(self) -> None:
        self.depth = 0
        self.max_depth = 0
        self.calls = 0

    def __call__(self) -> None:
        self.depth += 1
        self.calls += 1
        self.max_depth = max(self.max_depth, self.depth)
        if self.calls == 1:
            os.kill(os.getpid(), signal.SIGWINCH)
        self.depth -= 1


def test_wait_for_dismiss_never_nests_redraws(monkeypatch):
    redraw = _ResizingRedraw()
    _patch_tty_with_resize(monkeypatch)
    session_banner._wait_for_dismiss(redraw)
    assert redraw.max_depth == 1

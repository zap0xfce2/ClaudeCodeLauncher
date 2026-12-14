"""Alle Konstanten des Launchers – Farben, Layout, Keys, externe Binaries."""

import curses

# --- Curses Farb-Paar IDs ---
COLOR_PAIR_ORANGE = 1
COLOR_PAIR_GRAY = 2
COLOR_PAIR_GREEN = 3
COLOR_PAIR_YELLOW = 4

# --- xterm256-Farben mit 8-Color-Fallback ---
MIN_COLORS_FOR_XTERM256 = 256
CLAUDE_ORANGE_XTERM256_COLOR = 166  # Titel/Branding (~#DA7756)
CLAUDE_ORANGE_FALLBACK_COLOR = curses.COLOR_YELLOW
MENU_HIGHLIGHT_XTERM256_COLOR = 226  # aktive Auswahl
MENU_HIGHLIGHT_FALLBACK_COLOR = curses.COLOR_YELLOW
HINT_GRAY_XTERM256_COLOR = 245  # Status/Hints
HINT_GRAY_FALLBACK_COLOR = curses.COLOR_WHITE

# --- Key Codes ---
KEY_TAB = 9
KEY_ESC = 27
# Rückgabe-Aktionen von curses_select(allow_edit=True): Enter/Klick, Tab, d
SELECT_ACTION_CHOOSE = "choose"
SELECT_ACTION_EDIT = "edit"
SELECT_ACTION_DELETE = "delete"
KEY_BACKSPACE_DEL = 127
KEY_SPACE = 32
KEY_PRINTABLE_MAX = 126

# XTerm Any-Event-Mouse-Tracking manuell schalten, da curses.mousemask() mit
# REPORT_MOUSE_POSITION dies bei Apples mitgelieferter libncurses (5.4) nicht
# zuverlässig ans Terminal übersetzt (keine Bewegungs-Events ohne Klick).
XTERM_ENABLE_MOUSE_MOTION_TRACKING = "\x1b[?1003h"
XTERM_DISABLE_MOUSE_MOTION_TRACKING = "\x1b[?1003l"

# --- UI Layout ---
MENU_TITLE_ROW = 1
MENU_SEPARATOR_ROW = 2
MENU_START_ROW = 4
UI_PADDING_X = 2
MENU_RIGHT_COL_BUFFER = 10
MENU_COLUMN_GAP_X = 4  # Abstand zwischen Menüspalte 1 und Spalte 2
MENU_ITEM_PREFIX_WIDTH = 2  # Breite von "> " bzw. "  " Präfix vor jedem Label
USAGE_STATS_COL_WIDTH = (
    26  # Reservierte Breite für die Claude-Nutzungsstatistik-Spalte ganz rechts
)
USAGE_STATS_MIN_GAP = MENU_COLUMN_GAP_X

# Spalten-Zuordnung für curses_menu(); muss mit Action-Keys aus LauncherApp.get_menu_items() übereinstimmen.
WORKFLOW_ACTIONS = frozenset({"plan", "start", "export", "import"})

# --- Footer / Cheatsheet ---
RECENT_SHORTCUTS_MAX_ENTRIES = 6
# Ein-Buchstaben-Hotkeys aus curses_menu() mit Anzeigetext, gemeinsame Quelle für
# Footer (dynamischer Ausschnitt) und Cheatsheet ([h], vollständige Liste).
SHORTCUT_LABELS: dict[str, str] = {
    "r": "Refresh",
    "s": "Sitzung starten",
    "t": "Shell",
    "e": "Quick Export",
    "i": "Quick Import",
    "n": "Sessions",
    "p": "Prompts verwalten",
    "x": "Nach Export zurücksetzen",
    "o": "Überschreiben bestätigen",
    "h": "Hilfe",
    "q": "Beenden",
}
# Menü-Actions (LauncherApp.handle_action()), deren Nutzung in recent_shortcuts getrackt wird.
ACTION_TO_SHORTCUT: dict[str, str] = {
    "start": "s",
    "shell": "t",
    "plan": "p",
    "export_first": "e",
    "import_first": "i",
    "sessions": "n",
}

# --- Dateigrößen ---
BYTES_PER_KB = 1024
BYTES_PER_MB = 1024 * 1024

# --- rsync (Folder-Mode + Single-File Export/Import, lokal wie remote) ---
RSYNC_BINARY = "rsync"
RSYNC_BASE_ARGS = ["-a", "--delete"]
RSYNC_DELETE_EXCLUDED_ARG = "--delete-excluded"
RSYNC_FILE_COPY_ARGS = ["-a"]  # Single-File-Kopie, kein --delete nötig
RSYNC_GITIGNORE_FILENAME = ".gitignore"
RSYNC_GITIGNORE_IMPORT_FILTER_ARG = f"--filter=:- {RSYNC_GITIGNORE_FILENAME}"
# Steht vor den .gitignore-Filtern (first-match-wins): CLAUDE.md enthält Anweisungen und muss immer mit
RSYNC_GITIGNORE_ALWAYS_INCLUDE_ARG = "--include=CLAUDE.md"
RSYNC_DRY_RUN_ARG = "--dry-run"
# --itemize-changes liefert laut rsync-Doku im Probelauf exakt dieselben Zeilen wie im echten Lauf
RSYNC_ITEMIZE_ARG = "--itemize-changes"
# Item-Zeile: Update-Typ (<>ch.*) + Dateityp (fdLDS), z. B. ">f+++++++ datei" oder "*deleting alt"
RSYNC_ITEM_LINE_REGEX = r"^[<>ch.*][fdLDS]"
PERCENT_MAX = 100
# Zeilenanfang + Rest der Zeile löschen, damit eine kürzere Fortschrittszeile keine Reste stehen lässt
ANSI_REWRITE_LINE = "\r\x1b[K"

# --- Terminal leeren vor Claude-Start (launch_claude) ---
CLEAR_BINARY = "/usr/bin/clear"

# --- Session-Banner (session_banner.py, beide Binaries optional) ---
TOILET_BINARY = "toilet"
FIGLET_BINARY = "figlet"
# (Binary, Font) absteigend nach Größe: kurzer Name groß, langer klein.
# figlet nur als Rückfall, wo toilet fehlt (z. B. Alpine, kein Paket)
BANNER_FONTS_WIDEST_FIRST = (
    (TOILET_BINARY, "mono12"),
    (TOILET_BINARY, "mono9"),
    (TOILET_BINARY, "smmono12"),
    (TOILET_BINARY, "smblock"),
    (FIGLET_BINARY, "banner3"),
    (FIGLET_BINARY, "banner"),
    (FIGLET_BINARY, "3x5"),
)
# Die figlet-Fonts zeichnen Striche aus "#", die erst durch Blöcke gefüllt wirken
FIGLET_STROKE_CHAR = "#"
BANNER_FILL_CHAR = "█"
# Breiter als jedes Terminal, damit toilet/figlet nie umbrechen und die echte Breite messbar ist
BANNER_UNWRAPPED_WIDTH = 10_000
LOLCAT_BINARY = "lolcat"
ANSI_HIDE_CURSOR = "\x1b[?25l"
ANSI_SHOW_CURSOR = "\x1b[?25h"
# Folgebytes innerhalb dieser Zeit = Escape-Sequenz (Pfeiltaste), kein einzelnes ESC
ESC_SEQUENCE_TIMEOUT = 0.05
# Maximal pro Lesezugriff verworfene Bytes einer Escape-Sequenz
ESC_SEQUENCE_READ_SIZE = 32
# Maximal pro Lesezugriff verworfene SIGWINCH-Weckbytes (je Signal ein Byte)
WAKEUP_DRAIN_SIZE = 1024
# Banner-Tasten → Menü-Action (handle_action), identisch zu den Hauptmenü-Hotkeys; danach erscheint der Banner erneut
BANNER_KEY_ACTIONS = {"t": "shell", "e": "export_first"}

# --- Shell / Login-Shell-PATH ---
DEFAULT_SHELL = "/bin/zsh"
LOGIN_SHELL_PATH_PROBE_TIMEOUT = 5
PATH_PROBE_START_MARKER = "__PATH_START__"
PATH_PROBE_END_MARKER = "__PATH_END__"

# --- openusage CLI (Claude-Nutzungsstatistik) ---
OPENUSAGE_BINARY = "openusage"
OPENUSAGE_PROVIDER = "claude"
# Unser usage_cache.expires_at ist 1:1 aus openusages eigenem expiresAt übernommen, daher
# trifft jeder Refresh zwangsläufig auf einen kalten (nicht gecachten) Abruf, nie einen
# warmen. Gemessener kalter Abruf: ~3.1s – 3s Timeout ließ Refreshes praktisch immer
# fehlschlagen und den Cache wochenlang einfrieren.
OPENUSAGE_FETCH_TIMEOUT = 10
MINUTES_PER_HOUR = 60
MINUTES_PER_DAY = 1440

# --- Zwischenablage (Browse: Dateiname kopieren) ---
CLIPBOARD_BINARY = "pbcopy"
CLIPBOARD_COPY_TIMEOUT = 2
# OSC-52-Escape-Sequenz als pbcopy-Ersatz auf Nicht-macOS (Linux/headless): das
# Terminal-Programm des Users fängt sie ab und schreibt in dessen lokale
# Zwischenablage – funktioniert über SSH ganz ohne Display-Server (X11/Wayland).
OSC52_CLIPBOARD_TEMPLATE = "\x1b]52;c;{}\x07"

# --- Einrückung für Listen-Einträge (UI_PADDING_X + "> " Präfix) ---
ITEM_INDENT_X = UI_PADDING_X + 2  # = 4

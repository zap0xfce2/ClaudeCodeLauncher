"""Verwaltet Workspace-Operationen (Reset, Export, Import) – vollständig UI-frei.

Bestätigungs-/Fehlerdialoge liegen bewusst nicht hier, sondern in LauncherApp
(launcher_app.py), das diese Klasse orchestriert – dadurch bleibt WorkspaceManager
ohne curses testbar.
"""

import fnmatch
import os
import re
import shutil
import subprocess
import tempfile
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING

from .constants import (
    ANSI_REWRITE_LINE,
    BYTES_PER_KB,
    BYTES_PER_MB,
    PERCENT_MAX,
    RSYNC_BASE_ARGS,
    RSYNC_BINARY,
    RSYNC_DELETE_EXCLUDED_ARG,
    RSYNC_DRY_RUN_ARG,
    RSYNC_FILE_COPY_ARGS,
    RSYNC_GITIGNORE_FILENAME,
    RSYNC_GITIGNORE_IMPORT_FILTER_ARG,
    RSYNC_ITEM_LINE_REGEX,
    RSYNC_ITEMIZE_ARG,
)
from .remote_target import _remote_path_part

if TYPE_CHECKING:
    from .config_manager import ConfigManager

RSYNC_MISSING_MESSAGE = "rsync wurde nicht gefunden (Installation prüfen)"


def _is_rsync_item_line(line: str) -> bool:
    """True für eine --itemize-changes-Zeile (Datei, Ordner, Löschung), nicht für Info-/Fehlerausgaben."""
    return re.match(RSYNC_ITEM_LINE_REGEX, line) is not None


def _format_progress(label: str, done: int, total: int) -> str:
    """Überschreibbare Fortschrittszeile, z. B. "  Export:  42 % (120/285)"."""
    # Ändert sich die Quelle zwischen Probelauf und Sync, kann done > total werden
    done = min(done, total)
    percent = done * PERCENT_MAX // total
    return f"{ANSI_REWRITE_LINE}  {label}: {percent:3d} % ({done}/{total})"


def _format_counting(label: str, counted: int) -> str:
    """Überschreibbare Zählzeile während des Probelaufs, z. B. "  Export: zähle Einträge … 142"."""
    return f"{ANSI_REWRITE_LINE}  {label}: zähle Einträge … {counted}"


@dataclass
class OperationResult:
    """Ergebnis einer Export-/Import-Operation; error trägt den Fehlertext für Dialoge/Logs."""

    success: bool
    error: str | None = None


class WorkspaceManager:
    """Verwaltet Workspace-Operationen (Reset, Export, Import)."""

    def __init__(
        self,
        workspace_path: Path,
        config_manager: "ConfigManager | None" = None,
    ):
        self.workspace = Path(workspace_path)
        self.settings_file = self.workspace / "settings.local.json"
        self.config_manager = config_manager

    def is_empty(self) -> bool:
        """True wenn keine relevanten Dateien vorhanden sind (ignoriert settings.local.json/ignore_patterns)."""
        if not self.workspace.exists():
            return True
        patterns = self._get_ignore_patterns()
        return not any(
            item.is_file()
            and item != self.settings_file
            and self._is_file_ignored(item.name, patterns) is None
            for item in self.workspace.rglob("*")
        )

    def get_status(self) -> dict:
        """Liefert {is_empty, file_count, size_mb} nach denselben Ignore-Regeln wie is_empty()."""
        patterns = self._get_ignore_patterns()
        relevant_files = (
            [
                item
                for item in self.workspace.rglob("*")
                if item.is_file()
                and item != self.settings_file
                and self._is_file_ignored(item.name, patterns) is None
            ]
            if self.workspace.exists()
            else []
        )
        if not relevant_files:
            return {"is_empty": True, "file_count": 0, "size_mb": 0.0}

        total_size = sum(item.stat().st_size for item in relevant_files)

        return {
            "is_empty": False,
            "file_count": len(relevant_files),
            "size_mb": round(total_size / BYTES_PER_MB, 2),
        }

    def _build_content_entry(self, path: Path) -> tuple[str, str, float]:
        """Baut (relativer_pfad, Anzeigetext, mtime) für einen Datei- oder Punkt-Ordner-Eintrag.

        Bei Verzeichnissen (Punkt-Ordner) wird die Größe rekursiv aus allen
        enthaltenen Dateien summiert, statt den Ordnerinhalt einzeln aufzulisten.
        """
        rel_path = str(path.relative_to(self.workspace))
        if path.is_dir():
            size = sum(
                item.stat().st_size for item in path.rglob("*") if item.is_file()
            )
        else:
            # lstat statt stat: kaputte Symlinks (z. B. absolute Ziele in einem Rootfs) nicht auflösen
            size = path.lstat().st_size

        if size < BYTES_PER_KB:
            size_str = f"{size} B"
        elif size < BYTES_PER_MB:
            size_str = f"{size / BYTES_PER_KB:.1f} KB"
        else:
            size_str = f"{size / BYTES_PER_MB:.1f} MB"

        icon = "📁" if path.is_dir() else "📄"
        label = f"{icon} {rel_path}  ({size_str})"

        return rel_path, label, path.lstat().st_mtime

    def get_contents(self) -> list[tuple[str, str]]:
        """Dateiliste für curses_browse(), neueste zuerst.

        Nutzt os.walk() statt rglob(), damit Punkt-Ordner (z. B. .git) gezielt von
        der Rekursion ausgeschlossen werden können (dirnames-Pruning in-place) und
        als ein Eintrag mit rekursiv berechneter Gesamtgröße erscheinen statt mit
        ihrem vollständigen Inhalt gelistet zu werden.
        """
        if not self.workspace.exists():
            return []

        entries = []
        for root, dirnames, filenames in os.walk(self.workspace):
            root_path = Path(root)
            kept_dirnames = []
            for dirname in dirnames:
                if dirname.startswith("."):
                    entries.append(self._build_content_entry(root_path / dirname))
                else:
                    kept_dirnames.append(dirname)
            dirnames[:] = kept_dirnames

            for filename in filenames:
                entries.append(self._build_content_entry(root_path / filename))

        # Neueste zuerst, damit zuletzt bearbeitete Einträge in curses_browse() oben stehen.
        entries.sort(key=lambda entry: entry[2], reverse=True)
        return [(rel_path, label) for rel_path, label, _ in entries]

    @staticmethod
    def _delete_item(item: Path) -> None:
        """Löscht eine Datei oder ein Verzeichnis rekursiv."""
        if item.is_file():
            item.unlink()
        elif item.is_dir():
            shutil.rmtree(item)

    def _clear_directory(self) -> None:
        """Löscht alle Einträge in Workspace oder erstellt es neu."""
        if self.workspace.exists():
            for item in self.workspace.iterdir():
                self._delete_item(item)
        else:
            self.workspace.mkdir(parents=True, exist_ok=True)

    def _get_ignore_patterns(self, extra_key: str | None = None) -> list[str]:
        """Kombiniert die globale ignore_patterns-Basisliste mit optionalen Zusatz-Patterns
        unter extra_key (z. B. "export_ignore_patterns"); None liefert nur die Basisliste."""
        if not self.config_manager:
            return []
        base = self.config_manager.config.get("ignore_patterns", [])
        extra = self.config_manager.config.get(extra_key, []) if extra_key else []
        return [*base, *extra]

    def _get_exclude_args(self, pattern_key: str) -> list[str]:
        """Baut rsync --exclude-Argumente aus globalen + kontextspezifischen Ignore-Patterns."""
        return [
            f"--exclude={pattern}"
            for pattern in self._get_ignore_patterns(pattern_key)
        ]

    @staticmethod
    def _check_rsync_exit(returncode: int, stderr: str) -> None:
        """Wirft OSError bei Exit≠0, mit stderr als Fehlertext."""
        if returncode != 0:
            message = stderr.strip() or "unbekannter Fehler"
            raise OSError(f"rsync fehlgeschlagen (Exit {returncode}): {message}")

    @staticmethod
    def _run_rsync(cmd: list[str]) -> str:
        """Führt einen rsync-Befehl aus und gibt stdout zurück.

        Raises:
            OSError: Wenn rsync fehlt oder mit Fehler endet (z. B. SSH nicht erreichbar).
        """
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, check=False)
        except FileNotFoundError as e:
            raise OSError(RSYNC_MISSING_MESSAGE) from e
        WorkspaceManager._check_rsync_exit(result.returncode, result.stderr)
        return result.stdout

    @staticmethod
    def _count_rsync_items(cmd: list[str], label: str) -> int:
        """Anzahl der Item-Zeilen, die cmd übertragen/löschen würde (Probelauf via --dry-run).

        Zählt live mit, da der Probelauf bei großen Ordnern/SSH-Zielen spürbar dauert.
        """
        counted = 0
        dry_run_cmd = [cmd[0], RSYNC_DRY_RUN_ARG, *cmd[1:]]
        for counted, _ in enumerate(WorkspaceManager._stream_rsync_items(dry_run_cmd), start=1):
            print(_format_counting(label, counted), end="", flush=True)
        return counted

    @staticmethod
    def _stream_rsync_items(cmd: list[str]) -> Iterator[str]:
        """Führt cmd aus und liefert jede Item-Zeile, sobald rsync sie ausgibt.

        stderr landet in einer Temp-Datei statt einer Pipe, damit ein volles
        stderr-Pipe-Buffer den Prozess nicht blockiert, während stdout gelesen wird.

        Raises:
            OSError: Wenn rsync fehlt oder mit Fehler endet.
        """
        with tempfile.TemporaryFile(mode="w+") as stderr_file:
            try:
                process = subprocess.Popen(
                    cmd, stdout=subprocess.PIPE, stderr=stderr_file, text=True
                )
            except FileNotFoundError as e:
                raise OSError(RSYNC_MISSING_MESSAGE) from e
            with process:
                assert process.stdout is not None  # stdout=PIPE garantiert einen Stream
                for line in process.stdout:
                    if _is_rsync_item_line(line):
                        yield line
            stderr_file.seek(0)
            WorkspaceManager._check_rsync_exit(process.returncode, stderr_file.read())

    def _rsync_mirror(
        self,
        source: Path | str,
        destination: Path | str,
        pattern_key: str,
        delete_excluded: bool,
        progress_label: str,
        extra_filter_args: list[str] = (),
    ) -> None:
        """Spiegelt source nach destination via rsync (überträgt auch Löschungen), mit %-Anzeige."""
        cmd = [RSYNC_BINARY, *RSYNC_BASE_ARGS, RSYNC_ITEMIZE_ARG]
        if delete_excluded:
            cmd.append(RSYNC_DELETE_EXCLUDED_ARG)
        cmd.extend(extra_filter_args)
        cmd.extend(self._get_exclude_args(pattern_key))
        cmd.extend([f"{source}/", str(destination)])

        total = 0
        try:
            total = self._count_rsync_items(cmd, progress_label)
            for done, _ in enumerate(self._stream_rsync_items(cmd), start=1):
                if total:
                    print(_format_progress(progress_label, done, total), end="", flush=True)
        finally:
            if total:
                print()  # Fortschrittszeile abschließen, damit Folgemeldungen nicht darin landen

    def _rsync_copy_file(self, source: Path | str, destination: Path | str) -> None:
        """Kopiert eine einzelne Datei via rsync (lokal wie remote) statt shutil.copy2."""
        self._run_rsync([RSYNC_BINARY, *RSYNC_FILE_COPY_ARGS, str(source), str(destination)])

    @staticmethod
    def _is_file_ignored(filename: str, patterns: list[str]) -> str | None:
        """Erstes zutreffendes fnmatch-Pattern, oder None."""
        return next(
            (pattern for pattern in patterns if fnmatch.fnmatch(filename, pattern)),
            None,
        )

    def needs_overwrite_confirmation(self) -> bool:
        """True wenn vor einem Überschreiben nachgefragt werden soll (dont_ask_on_export_overwrite=False)."""
        dont_ask = (
            self.config_manager.config.get("dont_ask_on_export_overwrite", False)
            if self.config_manager
            else False
        )
        return not dont_ask

    def _respects_gitignore(self) -> bool:
        """True wenn .gitignore in Quelle/Ziel respektiert werden soll (respect_gitignore, Default False)."""
        return (
            self.config_manager.config.get("respect_gitignore", False)
            if self.config_manager
            else False
        )

    def _always_include_args(self) -> list[str]:
        """--include je Datei aus always_import_export; steht vor den .gitignore-Filtern (first-match-wins)."""
        names = (
            self.config_manager.config.get("always_import_export", [])
            if self.config_manager
            else []
        )
        return [f"--include={name}" for name in names]

    def _import_gitignore_filter_args(self) -> list[str]:
        """dir-merge liest .gitignore sender-seitig (Quelle) pro Verzeichnis, rekursiv, tolerant
        gegenüber Fehlen – daher ohne Vorab-Check immer anhängbar."""
        if not self._respects_gitignore():
            return []
        return [*self._always_include_args(), RSYNC_GITIGNORE_IMPORT_FILTER_ARG]

    def _export_gitignore_filter_args(self) -> list[str]:
        """merge liest die Wurzel-.gitignore des Workspace einmalig lokal ein und schickt die Regeln
        an den Empfänger – schützt ignorierte Dateien im Ziel vor --delete, auch bei SSH-Zielen.
        dir-merge statt merge wäre rekursiv, wird von openrsync (macOS) beim Löschen aber ignoriert.
        merge bricht bei fehlender Datei mit Exit 1 ab, daher Existenz-Check.
        """
        gitignore = self.workspace / RSYNC_GITIGNORE_FILENAME
        if not self._respects_gitignore() or not gitignore.is_file():
            return []
        return [*self._always_include_args(), f"--filter=merge,- {gitignore}"]

    def matched_ignore_pattern(self, filename: str, pattern_key: str) -> str | None:
        """Erstes zutreffendes Ignore-Pattern für filename unter pattern_key, oder None."""
        return self._is_file_ignored(filename, self._get_ignore_patterns(pattern_key))

    def reset(self) -> bool:
        """Löscht Workspace vollständig (alle Dateien und Verzeichnisse)."""
        try:
            self._clear_directory()
            print("✓ Workspace erfolgreich zurückgesetzt")
            return True
        except PermissionError as e:
            print(f"✗ Keine Berechtigung: {e}")
            return False
        except OSError as e:
            print(f"✗ Fehler beim Reset: {e}")
            return False

    def export_to(self, destination: Path | str) -> OperationResult:
        """Exportiert Workspace zu destination (Folder Mode, rsync-Mirror).

        destination als str bedeutet ein SSH-Remote-Ziel (z. B. "user@host:/pfad") und
        wird unverändert an rsync durchgereicht statt als lokaler Path interpretiert.
        Existenz-/Überschreib-Checks und die Reset-Nachfrage danach sind Sache des
        Aufrufers (LauncherApp) – diese Methode führt nur den Sync aus.
        """
        try:
            self._rsync_mirror(
                self.workspace,
                destination,
                "export_ignore_patterns",
                delete_excluded=False,
                progress_label="Export",
                extra_filter_args=self._export_gitignore_filter_args(),
            )
            print(f"✓ Erfolgreich exportiert nach: {destination}")
            return OperationResult(success=True)
        except PermissionError as e:
            print(f"✗ Keine Berechtigung: {e}")
            return OperationResult(success=False, error=str(e))
        except OSError as e:
            print(f"✗ Fehler beim Export: {e}")
            return OperationResult(success=False, error=str(e))

    def export_file_to(self, rel_file_path: str, destination: Path | str) -> OperationResult:
        """Exportiert eine einzelne Datei aus Workspace nach destination (lokal oder SSH-Remote).

        Ignore-Pattern-Warnung ist Sache des Aufrufers (matched_ignore_pattern()).
        """
        source_file = self.workspace / rel_file_path

        if not source_file.exists():
            return OperationResult(False, f"Datei nicht gefunden:\n{source_file}")

        try:
            if isinstance(destination, Path):
                destination.parent.mkdir(parents=True, exist_ok=True)
            self._rsync_copy_file(source_file, destination)
            return OperationResult(success=True)
        except PermissionError as e:
            return OperationResult(False, f"Keine Berechtigung:\n{e}")
        except OSError as e:
            return OperationResult(False, f"Fehler beim Export:\n{e}")

    def import_file_from(self, source_file: Path | str) -> OperationResult:
        """Importiert eine einzelne Datei nach Workspace-Root (lokal oder SSH-Remote).

        Der Not-Found-Guard greift nur bei lokaler source_file – ein Remote-Pfad kann
        ohne SSH-Verbindung nicht vorab geprüft werden, ein nicht erreichbares Ziel
        schlägt stattdessen als OSError beim rsync-Aufruf fehl.
        """
        if isinstance(source_file, Path) and not source_file.exists():
            return OperationResult(False, f"Quelldatei nicht gefunden:\n{source_file}")

        filename = (
            source_file.name
            if isinstance(source_file, Path)
            else PurePosixPath(_remote_path_part(source_file)).name
        )
        try:
            destination = self.workspace / filename
            self._rsync_copy_file(source_file, destination)
            return OperationResult(success=True)
        except PermissionError as e:
            return OperationResult(False, f"Keine Berechtigung:\n{e}")
        except OSError as e:
            return OperationResult(False, f"Fehler beim Import:\n{e}")

    def import_from(self, source: Path | str) -> OperationResult:
        """Importiert Workspace von source (Folder Mode, rsync-Mirror inkl. Löschungen).

        source als str bedeutet ein SSH-Remote-Ziel und wird unverändert an rsync
        durchgereicht. Existenz-/Verzeichnis-Checks und die "Workspace nicht leer"-
        Bestätigung sind Sache des Aufrufers (LauncherApp) – diese Methode führt nur
        den Sync aus.
        """
        try:
            self._rsync_mirror(
                source,
                self.workspace,
                "import_ignore_patterns",
                delete_excluded=True,
                progress_label="Import",
                extra_filter_args=self._import_gitignore_filter_args(),
            )
            print(f"✓ Erfolgreich importiert von: {source}")
            return OperationResult(success=True)
        except PermissionError as e:
            print(f"✗ Keine Berechtigung: {e}")
            return OperationResult(success=False, error=str(e))
        except OSError as e:
            print(f"✗ Fehler beim Import: {e}")
            return OperationResult(success=False, error=str(e))

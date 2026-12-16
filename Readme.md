# Claude Code Launcher

Curses-basierter Terminal-Launcher für das Management von Claude Code Sessions. Vereinfacht das Backup, Wiederherstellen und Wechseln zwischen verschiedenen Workspace-Verzeichnissen.

## Motivation

Ich wollte Claude Code nicht direkt in meinen Projekten rumfuhrwerken lassen und auch jenseits von Git Änderungen tracken. Mit diesem Tool wurde die Möglichkeit geschaffen, mein Projekt in einem weiteren separaten Ordner zu halten, ganz ohne dass Claude Code meine Git History kennt. Das Management sollte dabei sehr einfach sein.

## Features

- **Session-Management** – Neue Session im Workspace starten; benannte Sessions (Menüpunkt „🔖 Sessions“, Hotkey `n`) werden in `config.toml` gespeichert. Die gewählte Session wird aktiv, als Vollbild-Banner angezeigt (`toilet`/`lolcat`, Block-Schrift, die je nach Namenslänge und Fensterbreite kleiner wird, zentriert sich bei Größenänderung des Fensters neu, `ESC` oder `Ctrl+C` beendet Banner und Session, `t` öffnet eine Shell im Workspace und kehrt nach `exit` zum Banner zurück, `e` startet den Quick-Export und kehrt danach zum Banner zurück) und beim Start als `claude --name <session>` übergeben – gedacht für mehrere parallele Launcher-Instanzen (eine zeigt den Banner, eine startet Claude)
- **Export / Import** – Workspace als Backup sichern und wiederherstellen (Folder-Modus via `rsync`: Löschungen im Workspace werden ins Exportziel übertragen); jeder Export warnt, wenn das Ziel vom letzten Import-Pfad abweicht (außer seit diesem Import wurde der Workspace resettet); im Folder-Modus zeigt eine Fortschrittszeile den Stand in % (Basis: Anzahl übertragener/gelöschter Einträge, nicht Bytes – ein rsync-Probelauf zählt vorab und zeigt dabei live „zähle Einträge … N“)
- **Single-File-Modus** – Einzelne Dateien exportieren oder importieren
- **SSH-Remote-Ziele** – Export/Import unterstützen neben lokalen Pfaden auch rsync-Remote-Ziele im SSH-Style (`user@host:/pfad` oder `host:/pfad`), sowohl im Folder- als auch im Single-File-Modus
- **History** – Zuletzt verwendete Pfade werden gespeichert und vorgeschlagen; ein Import legt automatisch einen Export-Eintrag zum selben Pfad an, damit Quick-Export (`e`) direkt danach ohne Pfadauswahl funktioniert
- **Ignore-Patterns** – Konfigurierbare Filter für Export und Import (z. B. `.git`, `.env`); optional wird zusätzlich die `.gitignore` von Quelle (Import) bzw. Workspace (Export) automatisch respektiert (`respect_gitignore`), Ausnahmen wie `CLAUDE.md` über `always_import_export`
- **Config-Hotkeys** – Optionen direkt im Hauptmenü togglen
- **Shortcut-Cheatsheet** – Taste `h` zeigt eine Vollbild-Übersicht aller Shortcuts, schließt sich bei jedem beliebigen Tastendruck wieder
- **Dynamischer Footer** – zeigt neben `[h]`/`[q]` die bis zu sechs zuletzt verwendeten Shortcuts, sitzungsübergreifend in `config.toml` gemerkt
- **Maus-Navigation** – Hover wechselt die Auswahl, Klick bestätigt (Hauptmenü, Ja/Nein-Dialoge, Listen-Auswahl, Workspace-Inhalt anzeigen); per `config.toml` ab-/anschaltbar
- **Workspace-Übersicht** – Mehrspaltige, nach letzter Änderung sortierte Dateiliste für schnelle Projekterkennung in breiten Terminal-Fenstern; Punkt-Ordner (z. B. `.git`) erscheinen als ein Eintrag mit rekursiv berechneter Gesamtgröße statt mit ihrem vollständigen Inhalt; 📁/📄-Symbole unterscheiden Ordner- und Datei-Einträge; `Enter`/Maus-Klick kopiert den Dateinamen des markierten Eintrags in die Zwischenablage
- **Shell-Zugang** – Terminal im Workspace-Verzeichnis öffnen
- **Prompts verwalten** – konfigurierbarer Prompt-Manager (`prompt_manager_binary`/`prompt_manager_args` in `config.toml`, Default `qDrover`) im Workspace-Verzeichnis öffnen
- **Claude-Nutzungsstatistik** – Session-/Weekly-Auslastung samt "Aktualisiert"-Zeitstempel via `openusage`-CLI (falls installiert); wird in `config.toml` zwischengespeichert, sodass sie auch bei einer fehlgeschlagenen Neu-Abfrage sichtbar bleibt

## Voraussetzungen

- Python 3.11+
- `rsync` (für Export/Import, Folder- wie Single-File-Modus, auch für SSH-Remote-Ziele; auf macOS vorinstalliert)
- `toilet` und `lolcat` (optional, nur für den Session-Banner, z. B. `brew install toilet lolcat`; ohne `lolcat` ungefärbt, ohne `toilet` mit `figlet`-Fonts, ohne beides als einfacher Text)
- Prompt-Manager-CLI (optional, nur für „Prompts verwalten"; Name/Argumente über `prompt_manager_binary`/`prompt_manager_args` in `config.toml` konfigurierbar, Default [`qDrover`](https://github.com/zap0xfce2/qDrover))
- [Task](https://taskfile.dev) (nur für den Build)
- [uv](https://docs.astral.sh/uv/) (Dependency-Management; installiert auch [Nuitka](https://nuitka.net) für den Build)

## Linux/Alpine-Betrieb

Entwickelt und primär getestet auf macOS. Läuft grundsätzlich auch auf einer headless Alpine-Linux-VM (SSH/Terminal, kein X11/Wayland), mit folgenden Einschränkungen und Voraussetzungen:

- **Zusätzliche Systempakete** (`apk add`): `ncurses ncurses-terminfo` (curses-Runtime + `clear`-Binary), `gcc musl-dev` (nur für den Nuitka-Onefile-Build), `rsync` (Export/Import)
- **`patchelf`**: bewusst **kein** Systempaket – Alpines `apk`-Paket ist auf Version `0.18.0` fixiert, die Nuitka als bekannt fehlerhaft hart blockt (`FATAL: Error, patchelf version 0.18.0 is a known buggy release`). Kommt stattdessen automatisch über `uv sync` aus der `dev`-Dependency-Group in `pyproject.toml` (PyPI-Wheel, aktuelle Version)
- **`zstandard`**: ebenfalls automatisch über `uv sync` aus der `dev`-Dependency-Group (plattformunabhängig, kein `sys_platform`-Marker) – ohne das Paket kann Nuitka das Onefile-Binary nicht komprimieren (`WARNING: Onefile mode cannot compress without 'zstandard' package installed`), der Build funktioniert aber auch ohne, nur mit größerer Ausgabedatei
- **`ccache`**: optionales Systempaket (`apk add ccache`), beschleunigt nur wiederholte Nuitka-Rekompilierung – ohne installiertes Paket erscheint lediglich eine Warnung (`You are not using ccache`), kein Build-Fehler
- **Clipboard**: Kopiert Dateinamen (`Enter`/Klick in „Inhalt anzeigen") auf Nicht-macOS-Systemen per [OSC 52](https://sunaku.github.io/tmux-yank-osc52.html) statt `pbcopy` – das jeweilige Terminal-Programm (z. B. iTerm2, kitty, WezTerm, Windows Terminal, foot, alacritty) muss das unterstützen und fängt die Sequenz über SSH ab, ganz ohne Display-Server. Unterstützt das Terminal es nicht, passiert einfach nichts (kein Fehler sichtbar)
- **Session-Banner** (optional): `figlet` (`community`) und `lolcat` (`testing`) per `apk add`; `toilet` gibt es nicht als Paket, daher aus dem Quellcode bauen: `apk add build-base libcaca-dev`, Tarball [`toilet-0.3`](http://caca.zoy.org/files/toilet/toilet-0.3.tar.gz) laden und entpacken, dann `sed -i 's/0\.99\.beta18/0.99/g' configure && ./configure && make && sudo make install` – Alpines libcaca meldet sich als Version `0.99`, die `configure` ohne den `sed`-Patch als zu alt ablehnt
- **Login-Shell-PATH-Probe** (`_load_login_shell_path`): liest `$SHELL` dynamisch, nicht auf zsh hartcodiert – getestet mit zsh + oh-my-zsh; mit einer minimalistischen Shell wie BusyBox `ash` ungetestet

## Installation & Setup

```bash
uv sync
```

### Binary erstellen (optional)

```bash
task build
```

Erstellt via Nuitka eine eigenständige Binary (nur Build). `task` (Default-Task) baut zusätzlich, installiert nach `~/bin/ClaudeCodeLauncher` und räumt temporäre Dateien auf.

## Verwendung

### Was ist ein Workspace?

**Workspace** ist das Arbeitsverzeichnis einer Claude-Session – kein spezielles Konfigurationsverzeichnis. Es enthält projektspezifische Dateien wie `CLAUDE.md` oder `settings.local.json` und kann an beliebiger Stelle liegen (z. B. `/Users/alice/projects/meinem-workspace` oder `/Volumes/RamDisk/ClaudeCodeWorkspace`).

### Interaktiver Modus

Das ist der häufigste Verwendungsfall:

```bash
./ClaudeCodeLauncher /pfad/zu/meinem-workspace

# Mit benutzerdefinierter Config-Datei
./ClaudeCodeLauncher /pfad/zu/meinem-workspace --config /pfad/zur/config.toml
```

`config.toml` wird standardmäßig im selben Verzeichnis wie `ClaudeCodeLauncher` angelegt. Das geöffnete Workspace-Verzeichnis wird im Hauptmenü oben rechts angezeigt.

### Direkt-Modus (ohne Menü)

```bash
# Exportieren
./ClaudeCodeLauncher /pfad/zu/meinem-workspace --export /pfad/zum/backup

# Importieren
./ClaudeCodeLauncher /pfad/zu/meinem-workspace --import /pfad/zum/backup

# Export zu einem SSH-Remote-Ziel (rsync)
./ClaudeCodeLauncher /pfad/zu/meinem-workspace --export user@host:/pfad/zum/backup

# Mit benutzerdefiniertem Claude Binary
./ClaudeCodeLauncher /pfad/zu/meinem-workspace --claude-binary /usr/local/bin/claude
```

**Single-File-Erkennung** erfolgt automatisch:

- `--export /tmp/datei.json` → Dateiauswahl aus Workspace, Export als einzelne Datei
- `--export /tmp/backup` → Folder-Modus (komplettes Workspace)

Existieren im Workspace mehrere Dateien mit demselben Namen (in unterschiedlichen Unterordnern), exportiert der Single-File-Modus die erste gefundene und zeigt einen Hinweis, welche Datei das ist.

**SSH-Remote-Ziele** (`user@host:/pfad` oder `host:/pfad`) funktionieren identisch für Folder- und Single-File-Modus – Vorab-Checks wie "Ziel existiert bereits" entfallen dabei (ohne SSH-Verbindung nicht prüfbar), rsync übernimmt Merge/Overwrite selbst. `rsync://`-Daemon-Syntax wird nicht unterstützt.

### Alle CLI-Argumente

| Argument               | Beschreibung                                                             |
| ---------------------- | ------------------------------------------------------------------------ |
| `workspace`            | Pfad zum Arbeitsverzeichnis der Claude-Session (Workspace) **(Pflicht)** |
| `--export PATH`        | Exportiert Workspace direkt zum angegebenen Pfad (lokal oder `user@host:/pfad`) |
| `--import PATH`        | Importiert Workspace direkt vom angegebenen Pfad (lokal oder `user@host:/pfad`) |
| `--config PATH`        | Pfad zur Config-Datei (Standard: `./config.toml`)                        |
| `--claude-binary PATH` | Pfad zum Claude Binary (Standard: automatische Erkennung via PATH)       |

## Konfiguration

Die Datei `config.toml` wird automatisch im Script-Verzeichnis erstellt und kann manuell bearbeitet werden.

| Option                         | Typ    | Standard | Beschreibung                                                                                                                            |
| ------------------------------ | ------ | -------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| `max_history_entries`          | int    | `10`     | Maximale Anzahl an History-Einträgen                                                                                                    |
| `history`                      | Liste  | `[]`     | Gespeicherte Export/Import-Pfade mit Timestamps. Ein Import legt zusätzlich automatisch einen Export-Eintrag zum selben Pfad an (markiert intern als `synthetic`, taucht nicht als „Letzter Export“ im Menü auf, ermöglicht aber sofortiges Quick-Export via `e`)                                                                                         |
| `ignore_patterns`              | Liste  | `[]`     | Dateimuster, die in allen Kontexten gelten – Export, Import und die Leer-Prüfung (steuert ob `Reset`/`Exportieren`/`Inhalt anzeigen` im Menü erscheinen). Wird mit `export_ignore_patterns`/`import_ignore_patterns` kombiniert |
| `export_ignore_patterns`       | Liste  | `[]`     | Zusätzliche Dateimuster nur für den Export; passende Einträge im Exportziel (z. B. dessen `.git`/`.env`) bleiben unangetastet           |
| `import_ignore_patterns`       | Liste  | `[]`     | Zusätzliche Dateimuster nur für den Import                                                                                              |
| `respect_gitignore`            | bool   | `false`  | Respektiert zusätzlich die `.gitignore` der Quelle (Import, alle Ebenen) bzw. die Wurzel-`.gitignore` des Workspace (Export, schützt gitignorierte Dateien im Ziel vor Löschung, auch bei SSH-Zielen) |
| `always_import_export`         | Liste  | `[]`     | Dateinamen, die bei aktivem `respect_gitignore` trotz `.gitignore`-Treffer immer übertragen werden (Folder-Export/-Import). Leer = keine; Beispielconfig: `["CLAUDE.md", "qdrover.json"]` |
| `claude_env`                   | Dict   | `{}`     | Umgebungsvariablen für Claude beim Start (z. B. `{ANTHROPIC_MODEL: "claude-opus-4-6"}`)                                                 |
| `claude_instruction`           | string | `""`     | Anweisung, die beim Start automatisch als erster Prompt an Claude übergeben wird (leer = keine)                                         |
| `ask_for_reset`                | bool   | `true`   | Nach Folder-Export: Fragen ob Workspace zurückgesetzt werden soll                                                                       |
| `dont_ask_on_export_overwrite` | bool   | `false`  | Überschreib-Bestätigung beim Export unterdrücken                                                                                        |
| `mouse_navigation_enabled`     | bool   | `true`   | Maus-Hover/Klick in Hauptmenü, Ja/Nein-Dialogen, Listen-Auswahl und Workspace-Inhalt anzeigen                                           |
| `recent_shortcuts`             | Liste  | `[]`     | Zuletzt verwendete Hotkey-Buchstaben (neuestes zuerst, max. 6), bestimmt den dynamischen Footer-Ausschnitt. Automatisch gepflegt        |
| `usage_cache`                  | Dict   | `{}`     | Zwischengespeicherte Claude-Nutzungsstatistik der letzten erfolgreichen `openusage`-Abfrage. Automatisch gepflegt, nicht manuell ändern |
| `prompt_manager_binary`        | string | `"qDrover"` | Binary-Name/Pfad für den Prompt-Manager (Menüpunkt „Prompts verwalten", Hotkey `p`); `~` im Pfad wird aufgelöst                     |
| `prompt_manager_args`          | Liste  | `[]`     | Zusätzliche Argumente für den Prompt-Manager-Aufruf                                                                                     |
| `sessions`                     | Liste  | `[]`     | Gespeicherte Session-Namen (zuletzt verwendete zuerst), gepflegt über den Menüpunkt „🔖 Sessions“                                                  |
| `active_session`               | string | `""`     | Aktive Session (leer = keine); wird beim Start als `claude --name <session>` übergeben. Automatisch gesetzt, für alle Instanzen auf derselben `config.toml` sichtbar |
| `last_reset_timestamp`         | string | –        | Zeitstempel des letzten Resets (automatisch gesetzt, nicht manuell ändern); blendet „Letzter Export“/„Letzter Import“ aus, bis wieder exportiert bzw. importiert wird; unterdrückt außerdem die Export-Ziel-Warnung, solange seit dem Reset nicht importiert wurde |

`claude_instruction` wird manuell in `config.toml` gepflegt; eine Änderung wirkt nach Drücken von `r` (Refresh) im Hauptmenü, ohne den Launcher neu zu starten. `r` fragt außerdem immer sofort die aktuelle Claude-Nutzungsstatistik neu ab (statt bis zu 5 Minuten alte gecachte Werte zu zeigen).

**Empfohlene Ignore-Patterns:**

```toml
ignore_patterns = [".*", ".git", ".env", "*.pyc", "__pycache__"]
```

## Tastenkürzel

### Hauptmenü

| Taste               | Aktion                                                                                                        |
| ------------------- | ------------------------------------------------------------------------------------------------------------- |
| `↑` / `↓`           | Navigation                                                                                                    |
| `Tab` / `Shift+Tab` | Navigation (vor/zurück)                                                                                       |
| `←` / `→`           | Spalte wechseln (gleiche Zeile)                                                                               |
| Maus-Hover          | Auswahl wechselt zum Eintrag unter dem Zeiger (siehe `mouse_navigation_enabled`)                              |
| Maus-Klick          | Eintrag auswählen (= Enter)                                                                                   |
| `Enter` / `Space`   | Auswählen                                                                                                     |
| `h`                 | Shortcut-Cheatsheet anzeigen (alle Shortcuts, schließt bei beliebiger Taste)                                  |
| `r`                 | Status aktualisieren                                                                                          |
| `s`                 | Sitzung starten                                                                                               |
| `t`                 | Shell direkt öffnen                                                                                           |
| `p`                 | Prompts verwalten (konfigurierbarer Prompt-Manager, siehe `prompt_manager_binary`/`prompt_manager_args`)      |
| `e`                 | Export zum ersten Export-History-Eintrag (wie jeder Export: warnt, wenn der Pfad vom letzten Import abweicht) |
| `i`                 | Import vom ersten Import-History-Eintrag (mit bestehender Lösch-Rückfrage)                                    |
| `n`                 | Sessions verwalten (Auswahl zeigt Banner, `ESC` beendet ihn und deaktiviert die Session, `t` öffnet eine Shell, `e` Quick-Export) |
| `x`                 | `ask_for_reset` togglen (nicht mehr im Footer, nur im Cheatsheet)                                             |
| `o`                 | `dont_ask_on_export_overwrite` togglen (nicht mehr im Footer, nur im Cheatsheet)                              |
| `q`                 | Beenden                                                                                                       |

Der Footer zeigt neben `[h]`/`[q]` dynamisch die bis zu sechs zuletzt verwendeten Shortcuts (siehe `recent_shortcuts`).

### Ja/Nein-Dialoge

| Taste             | Aktion                                       |
| ----------------- | -------------------------------------------- |
| `←` / `→`         | Zwischen Ja/Nein wechseln                    |
| `Tab`             | Zwischen Ja/Nein wechseln                    |
| Maus-Hover        | Auswahl wechselt zu Ja/Nein unter dem Zeiger |
| Maus-Klick        | Auswahl unter dem Zeiger sofort bestätigen   |
| `Enter` / `Space` | Bestätigen                                   |
| `y` / `j`         | Direkt Ja                                    |
| `n`               | Direkt Nein                                  |
| `ESC`             | Abbrechen (= Nein)                           |

### Listen-Auswahl

| Taste                   | Aktion                                                               |
| ----------------------- | -------------------------------------------------------------------- |
| `↑` / `↓` / `Shift+Tab` | Navigation                                                           |
| `Tab`                   | Navigation nach unten (Standard) / Edit-Dialog öffnen (Pfad-Auswahl) |
| Maus-Hover              | Auswahl wechselt zum Eintrag unter dem Zeiger                        |
| Maus-Klick              | Auswahl bestätigen (= Enter, öffnet nicht den Edit-Dialog)           |
| `Enter`                 | Auswahl bestätigen (Pfad-Auswahl: direkt übernehmen ohne Edit)       |
| `d`                     | Eintrag löschen, mit Rückfrage (nur Session-Liste)                   |
| `ESC` / `q`             | Abbrechen                                                            |

Die Liste scrollt mit, wenn sie höher als das Terminal ist. Im Pfad-Auswahlmodus (`allow_edit`) öffnet `Tab` einen vorausgefüllten Edit-Dialog; `Enter` übernimmt den Pfad direkt.

In der Session-Liste gilt dasselbe: `Enter` aktiviert die Session und zeigt den Banner, `Tab` benennt sie um (leerer Name = löschen), `d` löscht sie nach Rückfrage; danach öffnet sich die Liste erneut. Eine noch aktive Session (z. B. nach geschlossenem Banner-Fenster) steht oben und ist mit `*` markiert. Solange sie aktiv ist, startet jede Instanz Claude mit `--name <session>`. Lösen: `n` → Session mit `*` per `Enter` öffnen → `ESC` (oder `Ctrl+C`) schließt den Banner und deaktiviert sie.

### Inhalt anzeigen

Mehrspaltige (`ls`-artige) Dateiliste, Spaltenzahl dynamisch nach Terminalbreite; sortiert nach letzter Änderung (neueste Dateien zuerst, oben links).

| Taste                   | Aktion                                                                                          |
| ----------------------- | ------------------------------------------------------------------------------------------------ |
| `↑` / `↓` / `Shift+Tab` | Scrollen (nach oben)                                                                              |
| `Tab`                   | Scrollen (nach unten)                                                                             |
| `←` / `→`               | Spalte wechseln                                                                                   |
| Maus-Hover              | Auswahl wechselt zum Eintrag unter dem Zeiger                                                     |
| `Enter` / Maus-Klick    | Dateiname (Basename) des markierten Eintrags in Zwischenablage kopieren (Ansicht bleibt offen)    |
| `ESC`                   | Zurück                                                                                             |

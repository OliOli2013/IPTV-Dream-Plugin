#!/bin/sh
#
# IPTV Dream - installer (GitHub ZIP) + GUI restart
# Obsługuje repo "płaskie" (plugin.py w root) oraz zagnieżdżone (Plugins/Extensions/IPTVDream).
#

# ===== Repo (Twoje) =====
GITHUB_OWNER="${GITHUB_OWNER:-OliOli2013}"
GITHUB_REPO="${GITHUB_REPO:-IPTV-Dream-Plugin}"
GITHUB_REF="${GITHUB_REF:-main}"          # branch lub tag (np. main albo v6.0.4)

# Docelowy katalog wtyczki w Enigma2
PLUGIN_DST="/usr/lib/enigma2/python/Plugins/Extensions/IPTVDream"

# Katalog tymczasowy
TMP_BASE=""
WORK=""
BACKUP=""
COMMITTED=0
LOCK="/tmp/iptvdream_install.lock"
LOCKED=0

# Restart GUI domyślnie TAK; wyłącz opcją --no-restart
RESTART_GUI=1

usage() {
  cat <<EOF
IPTV Dream installer

Użycie:
  ./installer.sh [--ref <branch|tag>] [--no-restart]

Opcje:
  --ref <x>        Instaluj z branch/tag (np. main, master, v6.0.4)
  --no-restart     Nie restartuj GUI po instalacji

Zmienne środowiskowe (opcjonalnie):
  GITHUB_OWNER, GITHUB_REPO, GITHUB_REF
EOF
  exit 0
}

log() { echo ">>> $*"; }

die() {
  echo "BŁĄD: $*" >&2
  exit 1
}

cleanup() {
  trap '' HUP INT TERM
  if [ "$COMMITTED" != 1 ]; then
    if [ -n "$WORK" ] && [ -d "$WORK/old" ]; then
      # Keep the original in place on every error before the switch.
      # If switching back fails, leave it available for manual recovery.
      log "Przywracanie poprzedniej wersji..."
      if [ -e "$PLUGIN_DST" ]; then
        mv "$PLUGIN_DST" "$WORK/failed" || WORK=""
      fi
      if [ -n "$WORK" ]; then
        mv "$WORK/old" "$PLUGIN_DST" || WORK=""
      fi
      if [ -z "$WORK" ]; then
        echo "BŁĄD: Przywróć ręcznie kopię z $BACKUP" >&2
        BACKUP=""
      fi
    fi
    [ -z "$BACKUP" ] || rm -rf "$BACKUP"
  fi
  [ -z "$WORK" ] || rm -rf "$WORK"
  [ -z "$TMP_BASE" ] || rm -rf "$TMP_BASE"
  [ "$LOCKED" != 1 ] || rmdir "$LOCK"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM

need_cmd() {
  command -v "$1" >/dev/null 2>&1 || die "Brak programu: $1"
}

validate_python_tree() {
  # Bez compileall/py_compile: dostepne takze w okrojonych obrazach Enigma2.
  python3 - "$1" <<'PYVALIDATE'
import os
import sys

root = sys.argv[1]
if not os.path.isdir(root):
    sys.stderr.write('BŁĄD: Brak katalogu do walidacji: %s\n' % root)
    sys.exit(1)

errors = 0
checked = 0

def walk_error(exc):
    global errors
    errors += 1
    sys.stderr.write('BŁĄD odczytu katalogu: %s\n' % exc)

for directory, subdirs, files in os.walk(root, onerror=walk_error):
    subdirs[:] = [name for name in subdirs if name not in
                  ('.git', '.github', '__pycache__', 'tests', 'docs', 'packaging')]
    for name in files:
        if not name.endswith('.py'):
            continue
        path = os.path.join(directory, name)
        try:
            with open(path, 'rb') as handle:
                compile(handle.read(), path, 'exec')
            checked += 1
        except Exception as exc:
            errors += 1
            sys.stderr.write('BŁĄD Python %s: %s\n' % (path, exc))

if errors:
    sys.stderr.write('BŁĄD: Nieudana walidacja (%s problemów).\n' % errors)
    sys.exit(1)
if not checked:
    sys.stderr.write('BŁĄD: Nie znaleziono plików Python do sprawdzenia.\n')
    sys.exit(1)
print('>>> Walidacja składni Python OK: %s plików (bez py_compile).' % checked)
PYVALIDATE
}

# ===== Parsowanie argumentów =====
while [ $# -gt 0 ]; do
  case "$1" in
    --ref)
      shift
      [ -n "$1" ] || die "Brak wartości po --ref"
      GITHUB_REF="$1"
      ;;
    --no-restart)
      RESTART_GUI=0
      ;;
    -h|--help)
      usage
      ;;
    *)
      die "Nieznana opcja: $1 (użyj --help)"
      ;;
  esac
  shift
done

echo "=================================================="
echo " IPTV Dream Installer - GitHub ZIP"
echo " Repo: ${GITHUB_OWNER}/${GITHUB_REPO}  Ref: ${GITHUB_REF}"
echo " Dest: ${PLUGIN_DST}"
echo " Restart GUI: $( [ "$RESTART_GUI" -eq 1 ] && echo TAK || echo NIE )"
echo "=================================================="

# OPKG marks explicitly installed packages as "user" on OpenPLi.
# Import checks also cover dependency failures after a partial image upgrade.
ensure_module() {
  module="$1"
  pkg="$2"
  if python3 -c "import $module" >/dev/null 2>&1; then
    return 0
  fi
  if command -v opkg >/dev/null 2>&1; then
    status=$(opkg status "$pkg" 2>/dev/null | sed -n 's/^Status: *//p' | head -n 1)
    case "$status" in
      "install user installed"|"install ok installed")
        die "Pakiet $pkg jest zainstalowany, ale Python nie może wczytać $module. Sprawdź spójność pakietów obrazu."
        ;;
    esac
    log "Brak $module. Instaluję $pkg z repozytorium obrazu."
    opkg install "$pkg" || die "Brak $pkg na tunerze. Odśwież listy pakietów poleceniem opkg update i ponów instalację."
  fi
  python3 -c "import $module" >/dev/null 2>&1 || die "Nie można wczytać $module. Doinstaluj $pkg z repozytorium systemu."
}

# ===== Wymagane narzędzia =====
need_cmd wget
need_cmd cp
need_cmd rm
need_cmd mkdir
need_cmd find
need_cmd head
need_cmd mktemp
need_cmd mv
need_cmd sync
need_cmd sleep
need_cmd python3
if [ "$RESTART_GUI" -eq 1 ]; then
  need_cmd init
fi

mkdir "$LOCK" || die "Nie można założyć blokady. Sprawdź, czy instalator IPTV Dream już działa."
LOCKED=1
TMP_BASE=$(mktemp -d /tmp/iptvdream_install.XXXXXX) || die "Nie mogę utworzyć katalogu tymczasowego."

ensure_module requests python3-requests
ensure_module twisted.internet.reactor python3-twisted-core
ensure_module zipfile python3-compression
ensure_module xml.sax.saxutils python3-xml

# ZIP URL (branch lub tag)
ZIP_URL_HEADS="https://github.com/${GITHUB_OWNER}/${GITHUB_REPO}/archive/refs/heads/${GITHUB_REF}.zip"
ZIP_URL_TAGS="https://github.com/${GITHUB_OWNER}/${GITHUB_REPO}/archive/refs/tags/${GITHUB_REF}.zip"
ZIP_FILE="$TMP_BASE/src.zip"

log "Pobieranie paczki (branch/tag)..."
wget -q -O "$ZIP_FILE" "$ZIP_URL_HEADS"
if [ $? -ne 0 ] || [ ! -s "$ZIP_FILE" ]; then
  wget -q -O "$ZIP_FILE" "$ZIP_URL_TAGS" || die "Nie mogę pobrać ZIP z GitHuba (branch/tag)."
fi

log "Rozpakowywanie..."
# Only unpack runtime candidates. No separate unzip executable is needed.
python3 - "$ZIP_FILE" "$TMP_BASE/unzip" <<'PYZIP' || die "Błąd rozpakowania ZIP."
import sys
import zipfile

with zipfile.ZipFile(sys.argv[1]) as archive:
    for member in archive.infolist():
        parts = member.filename.split("/")
        if ".." in parts or parts[0] == "" or "\\" in member.filename:
            raise SystemExit("Niepoprawna ścieżka ZIP")
        if member.is_dir() or any(x in (".github", "tests", "docs", "pliki", "packaging", "__pycache__") for x in parts):
            continue
        if member.filename.endswith((".ipk", ".deb", ".zip", ".html")):
            continue
        archive.extract(member, sys.argv[2])
PYZIP

# katalog główny rozpakowanego repo: IPTV-Dream-Plugin-main lub IPTV-Dream-Plugin-vX
ROOT_DIR="$(find "$TMP_BASE/unzip" -maxdepth 1 -type d -name "${GITHUB_REPO}-*" | head -n 1)"
[ -n "$ROOT_DIR" ] || die "Nie znaleziono katalogu repo po rozpakowaniu."

# ===== Wykrywanie struktury źródeł =====
NESTED_SRC="$ROOT_DIR/Plugins/Extensions/IPTVDream"
FLAT_SRC="$ROOT_DIR"

if [ -d "$NESTED_SRC" ]; then
  SRC_DIR="$NESTED_SRC"
  log "Wykryto strukturę zagnieżdżoną: Plugins/Extensions/IPTVDream"
elif [ -f "$FLAT_SRC/plugin.py" ] && [ -d "$FLAT_SRC/tools" ]; then
  SRC_DIR="$FLAT_SRC"
  log "Wykryto strukturę płaską (plugin.py w root repo)."
else
  # ostatnia próba: poszukaj katalogu IPTVDream w głębi
  FOUND="$(find "$ROOT_DIR" -type f -name "plugin.py" -path "*/IPTVDream/*" | head -n 1)"
  if [ -n "$FOUND" ]; then
    SRC_DIR="$(dirname "$FOUND")"
    log "Wykryto IPTVDream w głębi: $SRC_DIR"
  else
    die "Nie wykryto źródeł wtyczki (brak plugin.py/tools). Sprawdź strukturę repo."
  fi
fi

# Validate downloaded source before touching the installed version.
for REQUIRED in plugin.py dream_v6.py export_v2.py intro.py media_screen.py player.py runtime.json pic/intro.png core/playlist_loader.py tools/net.py tools/lang.py tools/runtime_package.py; do
  [ -f "$SRC_DIR/$REQUIRED" ] || die "Niepełne źródła aktualizacji: brak $REQUIRED."
done
validate_python_tree "$SRC_DIR" || die "Walidacja pobranych źródeł nie powiodła się. Stara wersja nie została zmieniona."
find "$SRC_DIR" -type d -name "__pycache__" -prune -exec rm -rf {} \; 2>/dev/null

log "Przygotowanie czystego runtime..."
PARENT=${PLUGIN_DST%/*}
mkdir -p "$PARENT" || die "Nie mogę utworzyć katalogu wtyczek."
if [ -L "$PLUGIN_DST" ] || { [ -e "$PLUGIN_DST" ] && [ ! -d "$PLUGIN_DST" ]; }; then
  die "Katalog wtyczki jest dowiązaniem lub plikiem. Instalacja przerwana."
fi
WORK=$(mktemp -d "$PARENT/.IPTVDream.XXXXXX") || die "Nie mogę przygotować nowej wersji."
STAGED_RUNTIME="$WORK/new"
python3 "$SRC_DIR/tools/runtime_package.py" "$SRC_DIR" "$STAGED_RUNTIME" || die "Nie można przygotować plików wtyczki."
for REQUIRED in plugin.py dream_v6.py core/playlist_loader.py; do
  [ -f "$STAGED_RUNTIME/$REQUIRED" ] || die "Brak pliku $REQUIRED w przygotowanej wersji."
done
validate_python_tree "$STAGED_RUNTIME" || die "Błąd walidacji runtime."
find "$STAGED_RUNTIME" -type f \( -name "*.py" -o -name "*.sh" \) -exec chmod 755 {} \;

if [ -d "$PLUGIN_DST" ]; then
  log "Tworzenie kopii poprzedniej wersji..."
  BACKUP=$(mktemp -d /tmp/IPTVDream_backup_XXXXXX) || die "Nie mogę utworzyć katalogu kopii."
  cp -a "$PLUGIN_DST/." "$BACKUP/" || die "Nie mogę wykonać pełnej kopii. Sprawdź wolne miejsce w /tmp."
  mv "$PLUGIN_DST" "$WORK/old" || die "Nie mogę przenieść wcześniejszej wersji."
fi
mv "$STAGED_RUNTIME" "$PLUGIN_DST" || die "Nie mogę włączyć nowej wersji."
validate_python_tree "$PLUGIN_DST" || die "Walidacja składni Python po instalacji nie powiodła się."
COMMITTED=1

if [ -n "$BACKUP" ] && [ -d "$BACKUP" ]; then
  log "Zachowano kopię poprzedniej wersji: $BACKUP"
fi
sync

echo "=================================================="
echo " OK: Instalacja zakończona."
echo "=================================================="

if [ "$RESTART_GUI" -eq 1 ]; then
  echo ">>> Restart GUI..."
  init 4 >/dev/null 2>&1
  sleep 2
  init 3 >/dev/null 2>&1
fi

exit 0

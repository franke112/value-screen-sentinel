#!/usr/bin/env bash
# Stream a CONSISTENT tar of the VSS project to stdout, for mgmt's nightly pull:
#
#   ssh vps 'stocks/tools/backup_stream.sh' | gzip > vss-$(date +%F).tgz
#
# * Excludes what stocks/.backup-exclude lists (re-creatable data; costs noted there).
# * data/vss.sqlite is NOT read live: SQLite's online-backup API copies it into a
#   temp dir first (a reader-safe snapshot, even while vss writes), and the copy goes
#   into the archive under its usual name, stocks/data/vss.sqlite -- so mgmt's checks
#   (stocks/.git/HEAD, .config/vss/vss.env, .config/systemd/user/vss.service,
#   stocks/data/vss.sqlite) still find what they look for.
# * Writes nothing but the temp copy, which it removes on exit. Never touches the live file.
#
# --snapshot-to DIR (relative to $HOME): write only the consistent copy to DIR/vss.sqlite
# and exit -- for an rsync pull that fetches files rather than a stream:
#
#   ssh vps 'stocks/tools/backup_stream.sh --snapshot-to .cache/vss-backup-snap'
set -euo pipefail
cd "$HOME"
mkdir -p "$HOME/.cache"
if [ "${1:-}" = "--snapshot-to" ]; then
  SNAP="${2:?--snapshot-to needs a directory}"
  mkdir -p "$SNAP"
else
  SNAP="$(mktemp -d "$HOME/.cache/vss-backup.XXXXXX")"
  trap 'rm -rf "$SNAP"' EXIT
fi

python3 - "$SNAP" <<'PY'
import pathlib, sqlite3, sys
out = pathlib.Path(sys.argv[1]) / "vss.sqlite"
src = sqlite3.connect("file:stocks/data/vss.sqlite?mode=ro", uri=True)
dst = sqlite3.connect(out)
src.backup(dst)
ok = dst.execute("PRAGMA integrity_check").fetchone()[0]
dst.close(); src.close()
if ok != "ok":
    sys.exit(f"backup_stream: snapshot integrity_check says {ok!r}")
PY

[ "${1:-}" = "--snapshot-to" ] && exit 0

tar cf - \
  --exclude-from=stocks/.backup-exclude \
  --exclude=stocks/data/vss.sqlite \
  stocks .config/vss .config/systemd/user \
  -C "$SNAP" --transform='s,^vss\.sqlite$,stocks/data/vss.sqlite,' vss.sqlite

"""List every "[LINK site]" placeholder left in the live databases (read-only), so links can be put back (F-523)."""

import os
import pathlib
import re
import sqlite3

d = pathlib.Path(os.environ.get("CLUBOPS_DATA_DIR", "/var/data/clubops"))
seen = set()
for f in sorted(d.rglob("*.db")):
    if "backups" in f.parts:
        continue
    db = sqlite3.connect(f"file:{f}?mode=ro", uri=True)
    for (t,) in db.execute("SELECT name FROM sqlite_master WHERE type='table'"):
        if t.startswith("items_fts"):
            continue
        for row in db.execute(f'SELECT * FROM "{t}"'):  # noqa: S608 - table names come from the file itself, read-only  # nosec B608
            for v in row:
                if not isinstance(v, str) or "[LINK " not in v:
                    continue
                for m in re.finditer(r"\[LINK [^\]]*\]", v):
                    s = v[max(0, m.start() - 90) : m.end() + 40].replace("\n", " ")
                    k = (f.name, s)
                    if k in seen:
                        continue
                    seen.add(k)
                    print(f"{f.relative_to(d)} | {t} | {row[0]} | ...{s}...")
    db.close()
print("found", len(seen))

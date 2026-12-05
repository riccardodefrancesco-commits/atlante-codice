# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.
"""Check that every file of Plane we changed is in atlante/modifiche-a-plane.md.

  python3 -I atlante/script/modifiche.py --verifica

It also looks inside the files: every block of lines that one of our saves changed needs an
ATLANTE mark on its lines or in the 3 lines above (a comment on top of a block covers it). Files
rewritten by atlante/script/marchio.py and files where a comment is not possible (texts, images,
libraries, emails) are skipped.

A file of Plane is one that exists in the Plane we started from (commit 6c16585). It must be
listed when it carries an ATLANTE mark, or when one of our saves (author with a zeta3.it address)
changed it and it still differs from that Plane. Files changed only by Plane's own fixes, taken
in the Monday checks, are not ours and are not asked for. Entries of the list can use * and
{a,b}. It also says when an entry of the list points to nothing.
"""

import fnmatch
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = "6c16585"
LIST = ROOT / "atlante" / "modifiche-a-plane.md"
OURS = ["--", ".", ":!atlante", ":!apps/api/plane/atlante", ":!apps/web/atlante", ":!CLAUDE.md"]


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def expand(pattern):
    match = re.search(r"\{([^{}]*)\}", pattern)
    if not match:
        return [pattern]
    head, tail = pattern[: match.start()], pattern[match.end() :]
    return [item for part in match.group(1).split(",") for item in expand(head + part + tail)]


NEAR = 3
NO_COMMENT = re.compile(
    r"\.(json|png|ico|gif|svg|webmanifest|lock|yaml|yml|md|html|css|toml|example|env)$"
    r"|Dockerfile|/locales/|setup\.sh|deployments/|/templates/emails/"
)
BRAND = "## File di Plane riscritti dallo script del marchio"


def unmarked_blocks(paths, our_commits, skip):
    """Blocks changed by our saves without an ATLANTE mark close by, as "file:line"."""
    found = []
    for path in sorted(paths):
        if NO_COMMENT.search(path) or skip(path):
            continue
        new = git("show", f"HEAD:{path}").split("\n")
        owner = {}
        for line in git("blame", "--line-porcelain", f"{BASE}..HEAD", "--", path).split("\n"):
            match = re.match(r"^([0-9a-f]{40}) \d+ (\d+)", line)
            if match:
                owner[int(match.group(2))] = match.group(1)
        diff = git("diff", "-U0", BASE, "HEAD", "--", path)
        for hunk in re.finditer(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", diff, re.M):
            start, count = int(hunk.group(3)), int(hunk.group(4) or 1)
            if count == 0:  # only lines taken away: who took them away (rules reviewer, fine 0.5, point 22)
                window = range(max(1, start - NEAR + 1), start + NEAR + 1)
                removed = int(hunk.group(1)), int(hunk.group(1)) + int(hunk.group(2) or 1) - 1
                mine = remover(path, *removed) in our_commits
            else:
                window = range(max(1, start - NEAR), start + count + 1)
                mine = any(owner.get(n) in our_commits for n in range(start, start + count))
            if mine and not any(MARK.search(new[n - 1]) for n in window if 0 < n <= len(new)):
                found.append(f"{path}:{start}")
    return found


# A mark with its reason: "ATLANTE:" followed by words, not a bare "ATLANTE" (rules reviewer, fine 0.5, point 22).
MARK = re.compile(r"ATLANTE:\s*\S")


def remover(path, first, last):
    """The commit that took away lines first-last of Plane's file: the one after the last commit that still had them
    (git blame --reverse)."""
    blame = git("blame", "--reverse", "--porcelain", "-L", f"{first},{last}", f"{BASE}..HEAD", "--", path)
    kept = blame.split(" ", 1)[0]
    after = git("rev-list", "--reverse", "--ancestry-path", f"{kept}..HEAD", "--", path).split()
    return after[0] if after else ""


def listed_patterns():
    """All the paths in the tables, and the ones of the first column (the listed files)."""
    patterns, first, brand = [], [], []
    in_brand = False
    for line in LIST.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            in_brand = line.startswith(BRAND)
        if not line.startswith("| "):
            continue
        for column, cell in enumerate(line.split("|")[1:-1]):
            for entry in re.findall(r"`([^`]+)`", cell):
                if " " not in entry and ("/" in entry or column == 0):
                    patterns.extend(expand(entry))
                    if in_brand:
                        brand.extend(expand(entry))
                    if column == 0:
                        first.extend(expand(entry))
    return patterns, first, brand


def main():
    patterns, first, brand = listed_patterns()
    exact = {p for p in patterns if "*" not in p}
    globs = [p for p in patterns if "*" in p]

    def is_listed(path):
        return path in exact or any(fnmatch.fnmatch(path, glob) for glob in globs)

    plane_files = set(git("ls-tree", "-r", "--name-only", BASE).split("\n"))
    changed = set(git("diff", "--name-only", BASE, "HEAD", *OURS).split("\n")) & plane_files
    marked = set(git("grep", "-l", "ATLANTE", "HEAD", *OURS).replace("HEAD:", "").split("\n")) & plane_files

    ours = set()
    our_commits = set()
    mine = False
    for line in git("log", "--no-merges", "--format=@%ae %H", "--name-only", f"{BASE}..HEAD", *OURS).split("\n"):
        if line.startswith("@"):
            email, commit = line[1:].split()
            mine = email.endswith("zeta3.it")
            if mine:
                our_commits.add(commit)
        elif line and mine:
            ours.add(line)

    missing = sorted(path for path in (marked | (ours & changed)) - {""} if not is_listed(path))
    current = set(git("ls-files").split("\n"))
    dangling = sorted(p for p in first if "*" not in p and not p.endswith("/") and p not in current)
    in_brand = lambda path: any(path == p or fnmatch.fnmatch(path, p) for p in brand)
    unmarked = unmarked_blocks(ours & changed, our_commits, in_brand)

    if missing or dangling or unmarked:
        if missing:
            print("File di Plane cambiati e non elencati in atlante/modifiche-a-plane.md:")
            print("\n".join(f"  {path}" for path in missing))
        if dangling:
            print("Righe dell'elenco che non portano a nessun file:")
            print("\n".join(f"  {path}" for path in dangling))
        if unmarked:
            print(f"Righe cambiate da noi senza un segno ATLANTE: entro {NEAR} righe (file:riga):")
            print("\n".join(f"  {place}" for place in unmarked))
        return 1
    print(f"Elenco delle modifiche a Plane: in ordine ({len(changed & (marked | ours))} file).")
    return 0


if __name__ == "__main__":
    if "--verifica" not in sys.argv:
        print(__doc__)
        sys.exit(2)
    sys.exit(main())

#!/usr/bin/env python3
"""
Keep ONE Claude artifact in sync with the built single-file guide.

A script cannot publish to claude.ai by itself: publishing goes through the
claude-artifacts connector, which only a Claude session holds. So the work is
split in two. This script does everything deterministic (stage the file, guard
its content, decide whether a publish is due, record what was published), and
the `publish-artifact` skill (.claude/skills/publish-artifact/SKILL.md) has
Claude call the connector in between.

State lives in publish/artifact.json (committed): the artifact's slug, its
title, and what was last published (sha256 of the staged file, commit, version).
Keeping the slug in the repo is what makes every publish UPDATE the same
artifact instead of creating a new one.

    python3 scripts/artifact_sync.py prepare [--build] [--allow-blocked]
        (optionally run `npm run dist -- --output=html --packaging=file`),
        stage build/output/app-router-guide.html as build/output/artifact/index.html
        with the claude:search meta tag added, refuse if a blocklisted term is
        present, then print a JSON summary (slug, sha256, whether it changed).
    python3 scripts/artifact_sync.py record --slug S --version V [--url U]
        write what was just published into publish/artifact.json.
    python3 scripts/artifact_sync.py status [--hook] [--quiet]
        say whether the artifact is behind the committed sources. --hook
        prints one line for a Claude Code SessionStart hook, only when behind.

Exit codes: 0 ok, 1 error, 3 blocked by the content guard.
"""
import argparse
import datetime
import hashlib
import html
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE_PATH = os.path.join(ROOT, "publish", "artifact.json")


BLOCKLIST_PATH = os.path.join(ROOT, "publish", "blocklist.local.json")


def load_blocklist(state):
    """The terms that must never be published: a "blocklist" in the state file, plus the
    gitignored publish/blocklist.local.json, which keeps the terms out of the repository."""
    terms = list(state.get("blocklist", []))
    if os.path.exists(BLOCKLIST_PATH):
        with open(BLOCKLIST_PATH, encoding="utf-8") as f:
            terms += json.load(f).get("blocklist", [])
    return terms


def load_state():
    with open(STATE_PATH) as f:
        return json.load(f)


def save_state(state):
    with open(STATE_PATH, "w") as f:
        json.dump(state, f, indent=2)
        f.write("\n")


def git(*args):
    out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    return out.returncode, out.stdout.strip()


def head_commit():
    code, sha = git("rev-parse", "HEAD")
    return sha if code == 0 else None


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def add_search_meta(doc, description):
    """The artifact host wants a claude:search meta right after <title>."""
    if 'name="claude:search"' in doc:
        return doc
    tag = f'<meta name="claude:search" content="{html.escape(description, quote=True)}" />'
    new, n = re.subn(r"</title>", lambda m: m.group(0) + "\n    " + tag, doc, count=1)
    return new if n else doc


def set_title(doc, title):
    return re.sub(r"<title>.*?</title>", f"<title>{html.escape(title)}</title>", doc,
                  count=1, flags=re.S)


def find_blocked(doc, terms):
    lowered = doc.lower()
    return [t for t in terms if t.lower() in lowered]


def cmd_prepare(args):
    state = load_state()
    if args.build:
        subprocess.run(["npm", "run", "dist", "--", "--output=html", "--packaging=file"],
                       cwd=ROOT, check=True)
    source = os.path.join(ROOT, state["source"])
    if not os.path.exists(source):
        sys.exit(f"error: {state['source']} not found; run `npm run dist` "
                 f"(or pass --build) first")
    with open(source, encoding="utf-8") as f:
        doc = f.read()

    blocked = find_blocked(doc, load_blocklist(state))
    if blocked and not args.allow_blocked:
        print(json.dumps({"ok": False, "blocked": blocked,
                          "message": "blocklisted terms found in the build; not staging. "
                                     "Remove them from the sources, or edit the blocklist "
                                     "in publish/blocklist.local.json."}, indent=2))
        sys.exit(3)

    doc = set_title(doc, state["title"])
    doc = add_search_meta(doc, state["searchDescription"])
    staged = os.path.join(ROOT, state["staged"])
    os.makedirs(os.path.dirname(staged), exist_ok=True)
    with open(staged, "w", encoding="utf-8") as f:
        f.write(doc)

    digest = sha256_file(staged)
    last = state.get("lastPublished") or {}
    print(json.dumps({
        "ok": True,
        "staged": staged,
        "bytes": os.path.getsize(staged),
        "sha256": digest,
        "slug": state.get("slug"),
        "title": state["title"],
        "icon": state.get("icon"),
        "changed": digest != last.get("sha256"),
        "action": "create" if not state.get("slug") else
                  ("update" if digest != last.get("sha256") else "none"),
        "blocked_overridden": blocked,
    }, indent=2))


def cmd_record(args):
    state = load_state()
    staged = os.path.join(ROOT, state["staged"])
    if state.get("slug") and state["slug"] != args.slug and not args.force:
        sys.exit(f"error: publish/artifact.json already tracks slug {state['slug']}; "
                 f"pass --force to switch artifacts")
    state["slug"] = args.slug
    if args.url:
        state["url"] = args.url
    state["lastPublished"] = {
        "version": args.version,
        "sha256": sha256_file(staged) if os.path.exists(staged) else None,
        "commit": head_commit(),
        "at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    save_state(state)
    print(json.dumps({"ok": True, "recorded": state["lastPublished"], "slug": args.slug}))


def behind_reason(state):
    """Why the artifact is behind the committed sources, or None if it is current."""
    if not state.get("slug"):
        return "no artifact has been published yet"
    last = state.get("lastPublished") or {}
    commit = last.get("commit")
    if not commit:
        return "no published commit is recorded"
    if git("cat-file", "-e", f"{commit}^{{commit}}")[0] != 0:
        return f"the last published commit {commit[:8]} is not in this clone"
    code, changed = git("diff", "--name-only", commit, "HEAD", "--", *state["contentPaths"])
    if code == 0 and changed:
        n = len(changed.splitlines())
        return f"{n} content file(s) changed since the last publish ({commit[:8]})"
    return None


def cmd_status(args):
    state = load_state()
    reason = behind_reason(state)
    if args.hook:
        if reason and state.get("slug"):
            print(f"The App Router Guide artifact is behind: {reason}. "
                  f"Run the publish-artifact skill to update it.")
        return
    if not args.quiet:
        print(json.dumps({"slug": state.get("slug"), "url": state.get("url"),
                          "behind": bool(reason), "reason": reason,
                          "lastPublished": state.get("lastPublished")}, indent=2))
    sys.exit(0)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare", help="stage and guard the file to publish")
    p.add_argument("--build", action="store_true", help="run the single-file dist first")
    p.add_argument("--allow-blocked", action="store_true",
                   help="stage even if blocklisted terms are present")
    p.set_defaults(fn=cmd_prepare)
    r = sub.add_parser("record", help="record a successful publish")
    r.add_argument("--slug", required=True)
    r.add_argument("--version", required=True)
    r.add_argument("--url")
    r.add_argument("--force", action="store_true")
    r.set_defaults(fn=cmd_record)
    s = sub.add_parser("status", help="is the artifact behind the sources?")
    s.add_argument("--hook", action="store_true")
    s.add_argument("--quiet", action="store_true")
    s.set_defaults(fn=cmd_status)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()

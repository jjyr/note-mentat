#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import posixpath
import re
import shutil
import subprocess
import sys
import time
import unicodedata
import urllib.parse
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any


STATE_VERSION = 2
PLAN_VERSION = 1

MARK_START = "<!-- note-mentat:related:start -->"
MARK_END = "<!-- note-mentat:related:end -->"
MERGE_START = "<!-- note-mentat:merge:start -->"
MERGE_END = "<!-- note-mentat:merge:end -->"

GENERATED_RELATED_RE = re.compile(
    r"\n*## [^\n]+\n\n"
    r"<!-- (?:note-mentat|vault-organizer):related:start -->"
    r"[\s\S]*?"
    r"<!-- (?:note-mentat|vault-organizer):related:end -->\n*",
    re.MULTILINE,
)
GENERATED_MERGE_RE = re.compile(
    r"\n*<!-- note-mentat:merge:start -->[\s\S]*?<!-- note-mentat:merge:end -->\n*",
    re.MULTILINE,
)

EXCLUDE_SOURCE_DIRS = {
    ".git",
    ".obsidian",
    ".trash",
    "node_modules",
    "Indexes",
    "Collections",
    ".note-mentat",
}
EXCLUDE_VALIDATION_DIRS = {".git", ".obsidian", ".trash", "node_modules", ".note-mentat"}
NEVER_REMOVE_DIRS = EXCLUDE_VALIDATION_DIRS | {"Indexes", "Collections"}

STOPWORDS = {
    "the",
    "and",
    "for",
    "with",
    "this",
    "that",
    "from",
    "into",
    "notes",
    "note",
    "index",
    "related",
    "home",
    "collection",
    "collections",
    "vault",
    "markdown",
}

SENSITIVE_TERMS = [
    "password",
    "passphrase",
    "seed",
    "mnemonic",
    "private key",
    "secret",
    "token",
    "api key",
    "bank",
    "card",
    "account number",
    "passport",
    "id card",
    "tax",
    "medical",
    "health",
    "diagnosis",
    "invoice",
    "address",
    "visa",
    "ssn",
    "phone",
    "email",
    "private",
    "confidential",
]

DEFAULT_LABELS = {
    "categories": "Categories",
    "collections": "Collections",
    "coverage": "Coverage",
    "source_notes": "Source notes",
    "notes": "Notes",
    "fragments": "Fragments",
    "related_categories": "Related Categories",
    "rules": "Rules",
    "include_rules": "Include",
    "exclude_rules": "Exclude",
    "collected_fragments": "Collected Fragments",
    "home": "Home",
    "index": "Index",
    "secondary_indexes": "Related indexes",
    "collection": "Collection",
    "related_notes": "Related notes",
    "related_heading": "Related",
    "none": "None yet.",
    "merge_sources": "Source Notes",
}


@dataclass
class ScanResult:
    payload: dict[str, Any]
    current_paths: set[str]
    statuses: dict[str, str]
    previous_state: dict[str, Any]


@dataclass
class PlanContext:
    plan: dict[str, Any]
    state: dict[str, Any]
    scan: ScanResult
    scope: dict[str, Any]
    home: dict[str, Any]
    labels: dict[str, str]
    categories: list[dict[str, Any]]
    category_by_id: dict[str, dict[str, Any]]
    collections: list[dict[str, Any]]
    collection_by_id: dict[str, dict[str, Any]]
    assignments: dict[str, dict[str, Any]]
    deleted_paths: set[str]
    touched_source_paths: set[str]


class PlanError(ValueError):
    pass


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scan and apply Note Mentat agent plans.")
    parser.add_argument(
        "command",
        nargs="?",
        default="index",
        choices=["scan", "index", "reorg", "schedule"],
    )
    parser.add_argument("root", nargs="?")
    parser.add_argument("--output", help="Inventory output path for scan. Relative paths are under the vault root.")
    parser.add_argument("--plan-file", help="Agent-authored Note Mentat plan JSON.")
    parser.add_argument("--apply", action="store_true", help="Write changes. Without it, report a dry-run summary.")
    parser.add_argument("--move-root", default=".", help="Optional wrapper dir for reorg destinations.")
    parser.add_argument(
        "--confirm-reorg-risk",
        action="store_true",
        help="Allow reorg apply when the vault is dirty or not under git after explicit user confirmation.",
    )
    parser.add_argument(
        "--max-chars",
        type=int,
        default=0,
        help="Maximum body characters used for token and keyword signal extraction. 0 means full note.",
    )
    parser.add_argument("--taxonomy-review", action="store_true", help="Force scan requiresPlan for agent taxonomy review.")
    parser.add_argument("--no-cache", action="store_true", help="Ignore prior state while scanning.")
    return parser.parse_args()


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def read_bytes(path: Path) -> bytes:
    return path.read_bytes()


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_text_if_changed(root: Path, rel: str, content: str, apply: bool, changed: list[str]) -> bool:
    normalized = content.rstrip("\n") + "\n"
    absolute = root / rel
    previous = read_text(absolute) if absolute.exists() else None
    if previous == normalized:
        return False
    changed.append(rel)
    if apply:
        absolute.parent.mkdir(parents=True, exist_ok=True)
        absolute.write_text(normalized, encoding="utf-8")
    return True


def state_path(root: Path) -> Path:
    return root / ".note-mentat" / "state.json"


def inventory_path(root: Path) -> Path:
    return root / ".note-mentat" / "inventory.json"


def load_state(root: Path) -> dict[str, Any]:
    path = state_path(root)
    if not path.exists():
        return {"version": STATE_VERSION, "files": {}, "assignments": {}}
    try:
        data = json.loads(read_text(path))
    except json.JSONDecodeError:
        return {"version": STATE_VERSION, "files": {}, "assignments": {}}
    if data.get("version") != STATE_VERSION:
        return {"version": STATE_VERSION, "files": {}, "assignments": {}}
    data.setdefault("files", {})
    data.setdefault("assignments", {})
    return data


def strip_generated_blocks(text: str) -> str:
    text = GENERATED_RELATED_RE.sub("", text)
    return GENERATED_MERGE_RE.sub("", text)


def rel_to_root(path: Path, root: Path) -> str:
    return str(path.relative_to(root)).replace(os.sep, "/")


def without_ext(rel: str) -> str:
    return rel[:-3] if rel.endswith(".md") else rel


def base_title(rel: str) -> str:
    return Path(rel).stem


def wiki_link(rel: str, alias: str | None = None) -> str:
    target = without_ext(rel)
    alias = alias or base_title(rel)
    return f"[[{target}]]" if alias == target else f"[[{target}|{alias}]]"


def first_useful_line(text: str) -> str:
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("<!-- note-mentat:"):
            continue
        line = re.sub(r"^#{1,6}\s+", "", line)
        line = re.sub(r"^[-*]\s+", "", line)
        line = re.sub(r"^\[[ xX]\]\s+", "", line)
        return re.sub(r"\s+", " ", line.replace("|", "/")).strip()
    return ""


def is_cjk(char: str) -> bool:
    try:
        return "CJK UNIFIED IDEOGRAPH" in unicodedata.name(char)
    except ValueError:
        return False


def sensitive_note(rel: str, text: str) -> bool:
    haystack = f"{rel}\n{text}".lower()
    return any(term in haystack for term in SENSITIVE_TERMS)


def extract_tokens(rel: str, text: str, max_chars: int) -> list[str]:
    body = text if max_chars <= 0 else text[:max_chars]
    source = f"{rel}\n{body}".lower()
    raw = re.findall(r"[^\W_][\w-]{1,40}", source, flags=re.UNICODE)
    tokens: set[str] = set()
    for token in raw:
        cleaned = token.strip("-_")
        if len(cleaned) < 2 or cleaned in STOPWORDS:
            continue
        tokens.add(cleaned)
        cjk = "".join(ch for ch in cleaned if is_cjk(ch))
        if len(cjk) >= 2:
            for i in range(len(cjk) - 1):
                tokens.add(cjk[i : i + 2])
            if len(cjk) <= 8:
                tokens.add(cjk)
    return sorted(tokens)[:300]


def keyword_candidates(rel: str, text: str, max_chars: int) -> list[dict[str, Any]]:
    body = text if max_chars <= 0 else text[:max_chars]
    source = f"{rel}\n{body}".lower()
    counts: dict[str, int] = {}
    for token in re.findall(r"[^\W_][\w-]{1,40}", source, flags=re.UNICODE):
        cleaned = token.strip("-_")
        if len(cleaned) < 2 or cleaned in STOPWORDS:
            continue
        counts[cleaned] = counts.get(cleaned, 0) + 1
        cjk = "".join(ch for ch in cleaned if is_cjk(ch))
        if len(cjk) >= 2:
            for i in range(len(cjk) - 1):
                pair = cjk[i : i + 2]
                counts[pair] = counts.get(pair, 0) + 1
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return [{"token": token, "count": count} for token, count in ranked[:30]]


def extract_headings(text: str) -> list[str]:
    headings = []
    for line in text.splitlines():
        match = re.match(r"^(#{1,6})\s+(.+?)\s*$", line)
        if match:
            headings.append(match.group(2).strip())
    return headings[:30]


def safe_segment(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    value = re.sub(r"[^\w .-]+", "-", normalized, flags=re.UNICODE)
    value = re.sub(r"\s+", " ", value)
    value = re.sub(r"-+", "-", value).strip(" .-")
    return (value[:100] or "Untitled")


def safe_rel_path(value: Any, *, require_md: bool = False, allow_dot: bool = False) -> str:
    if not isinstance(value, str) or not value.strip():
        raise PlanError(f"unsafe path: {value!r}")
    value = value.strip().replace("\\", "/")
    if "\x00" in value or value.startswith("~"):
        raise PlanError(f"unsafe path: {value!r}")
    if value == "." and allow_dot:
        return "."
    pure = PurePosixPath(value)
    if pure.is_absolute():
        raise PlanError(f"absolute path is not allowed: {value}")
    parts = pure.parts
    if any(part in {"", ".", ".."} for part in parts):
        raise PlanError(f"path traversal is not allowed: {value}")
    normalized = pure.as_posix()
    if require_md and not normalized.endswith(".md"):
        raise PlanError(f"Markdown path required: {value}")
    return normalized


def safe_source_path(value: Any) -> str:
    rel = safe_rel_path(value, require_md=True)
    first = rel.split("/", 1)[0]
    if first in EXCLUDE_SOURCE_DIRS or rel == "Home.md":
        raise PlanError(f"not a source note path: {rel}")
    return rel


def safe_dir_path(value: Any) -> str:
    rel = safe_rel_path(value, allow_dot=False)
    if rel.endswith(".md"):
        raise PlanError(f"directory path must not end in .md: {rel}")
    first = rel.split("/", 1)[0]
    if first in {".git", ".obsidian", ".trash", "node_modules", ".note-mentat"}:
        raise PlanError(f"unsafe destination dir: {rel}")
    return rel


def safe_destination_name(value: Any, source_path: str) -> str:
    if value is None:
        value = Path(source_path).name
    if not isinstance(value, str) or "/" in value or "\\" in value:
        raise PlanError(f"destination_name must be a filename: {value!r}")
    name = safe_segment(Path(value).stem)
    return f"{name}.md"


def safe_id(value: Any, label: str) -> str:
    if not isinstance(value, str) or not re.match(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$", value):
        raise PlanError(f"{label} must be a stable slug id: {value!r}")
    return value


def walk_md(root: Path, exclude_dirs: set[str]) -> list[Path]:
    out: list[Path] = []
    for current, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in exclude_dirs]
        for file in files:
            if file.endswith(".md"):
                out.append(Path(current) / file)
    return sorted(out)


def walk_source_md(root: Path, home: str = "Home.md") -> list[Path]:
    return [path for path in walk_md(root, EXCLUDE_SOURCE_DIRS) if rel_to_root(path, root) != home]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def extract_wiki_links(text: str) -> list[str]:
    links = []
    for match in re.finditer(r"!?\[\[([^\]]+)\]\]", text):
        target = match.group(1).split("|", 1)[0].strip()
        if target:
            links.append(target)
    return links


def extract_markdown_links(text: str) -> list[str]:
    links = []
    for match in re.finditer(r"(?<!!)\[[^\]]+\]\(([^)\s]+(?:\.md)(?:#[^)]+)?)\)", text):
        links.append(match.group(1).strip())
    return links


def strip_anchor(target: str) -> str:
    return target.split("#", 1)[0].strip()


def decode_link_target(target: str) -> str:
    return urllib.parse.unquote(target).replace("\\", "/")


def build_existing_indexes(paths: set[str]) -> tuple[set[str], dict[str, list[str]]]:
    no_ext = {without_ext(path) for path in paths}
    by_base_sets: dict[str, set[str]] = {}
    for path in paths:
        by_base_sets.setdefault(base_title(path), set()).add(path)
        by_base_sets.setdefault(without_ext(path), set()).add(path)
    by_base = {key: sorted(value) for key, value in by_base_sets.items()}
    return no_ext, by_base


def resolve_wiki_target(target: str, existing_paths: set[str], existing_no_ext: set[str], base_index: dict[str, list[str]]) -> str | None:
    clean = decode_link_target(strip_anchor(target))
    if not clean:
        return None
    if clean.endswith(".md"):
        clean = clean[:-3]
    if "/" in clean:
        return f"{clean}.md" if clean in existing_no_ext else None
    matches = base_index.get(clean, [])
    return matches[0] if len(matches) == 1 else None


def resolve_markdown_target(current_rel: str, target: str, existing_paths: set[str]) -> str | None:
    clean = decode_link_target(strip_anchor(target))
    if not clean.endswith(".md") or re.match(r"^[a-z][a-z0-9+.-]*:", clean, re.I):
        return None
    if clean.startswith("/"):
        candidate = clean.lstrip("/")
    else:
        candidate = posixpath.normpath(posixpath.join(posixpath.dirname(current_rel), clean))
    if candidate.startswith("../"):
        return None
    return candidate if candidate in existing_paths else None


def note_links(rel: str, text: str, existing_paths: set[str], existing_no_ext: set[str], base_index: dict[str, list[str]]) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for target in extract_wiki_links(text):
        resolved = resolve_wiki_target(target, existing_paths, existing_no_ext, base_index)
        record = ("wiki", target)
        if record not in seen:
            out.append({"type": "wiki", "target": target, "resolved_path": resolved or ""})
            seen.add(record)
    for target in extract_markdown_links(text):
        resolved = resolve_markdown_target(rel, target, existing_paths)
        record = ("markdown", target)
        if record not in seen:
            out.append({"type": "markdown", "target": target, "resolved_path": resolved or ""})
            seen.add(record)
    return out


def similarity(a_tokens: list[str], b_tokens: list[str]) -> float:
    at = set(a_tokens)
    bt = set(b_tokens)
    if not at or not bt:
        return 0.0
    shared = len(at & bt)
    if shared == 0:
        return 0.0
    return shared / math.sqrt(len(at) * len(bt))


def file_inventory(path: Path, root: Path, max_chars: int) -> dict[str, Any]:
    rel = rel_to_root(path, root)
    raw = read_bytes(path)
    raw_text = raw.decode("utf-8", errors="replace")
    text = strip_generated_blocks(raw_text)
    stat = path.stat()
    lines = text.splitlines()
    nonempty = sum(1 for line in lines if line.strip())
    tokens = extract_tokens(rel, text, max_chars)
    return {
        "path": rel,
        "mtime_ns": stat.st_mtime_ns,
        "size": stat.st_size,
        "sha256": sha256_bytes(raw),
        "chars": len(text),
        "nonempty": nonempty,
        "headings": extract_headings(text),
        "first_line": first_useful_line(text),
        "tokens": tokens,
        "keyword_candidates": keyword_candidates(rel, text, max_chars),
        "links": [],
        "backlinks": [],
        "fragment_candidate": {
            "value": nonempty < 5 or len(text) < 300,
            "reason": "nonempty<5 or chars<300",
        },
        "sensitive": sensitive_note(rel, text),
        "similarity_candidates": [],
    }


def build_scan(root: Path, max_chars: int, taxonomy_review: bool, no_cache: bool) -> ScanResult:
    state = {"version": STATE_VERSION, "files": {}, "assignments": {}} if no_cache else load_state(root)
    home = state.get("home", {}).get("path", "Home.md")
    files = walk_source_md(root, home)
    current = [file_inventory(path, root, max_chars) for path in files]
    current_paths = {item["path"] for item in current}
    existing_no_ext, base_index = build_existing_indexes(current_paths)

    previous_files = state.get("files", {})
    previous_paths = set(previous_files)
    deleted_paths = sorted(previous_paths - current_paths)
    deleted_by_sha: dict[str, list[str]] = {}
    for old_path in deleted_paths:
        old_sha = previous_files.get(old_path, {}).get("sha256")
        if old_sha:
            deleted_by_sha.setdefault(old_sha, []).append(old_path)

    statuses: dict[str, str] = {}
    for item in current:
        rel = item["path"]
        previous = previous_files.get(rel)
        if not previous:
            status = "new"
        elif previous.get("sha256") != item["sha256"]:
            status = "modified"
        else:
            status = "unchanged"
        if status == "new" and item["sha256"] in deleted_by_sha:
            status = "moved_candidate"
            item["moved_candidate"] = deleted_by_sha[item["sha256"]][0]
        item["status"] = status
        statuses[rel] = status

    path_to_item = {item["path"]: item for item in current}
    backlink_map: dict[str, list[str]] = {item["path"]: [] for item in current}
    for item in current:
        text = strip_generated_blocks(read_text(root / item["path"]))
        links = note_links(item["path"], text, current_paths, existing_no_ext, base_index)
        item["links"] = links
        for link in links:
            resolved = link.get("resolved_path")
            if resolved and resolved in backlink_map and item["path"] not in backlink_map[resolved]:
                backlink_map[resolved].append(item["path"])
    for rel, backlinks in backlink_map.items():
        path_to_item[rel]["backlinks"] = sorted(backlinks)

    for item in current:
        ranked = []
        for other in current:
            if other["path"] == item["path"]:
                continue
            score = similarity(item["tokens"], other["tokens"])
            if score > 0:
                ranked.append({"path": other["path"], "score": round(score, 4)})
        item["similarity_candidates"] = sorted(ranked, key=lambda row: (-row["score"], row["path"]))[:8]

    changes = {
        "new": sorted(path for path, status in statuses.items() if status == "new"),
        "modified": sorted(path for path, status in statuses.items() if status == "modified"),
        "moved_candidate": sorted(path for path, status in statuses.items() if status == "moved_candidate"),
        "deleted": deleted_paths,
        "unchanged_count": sum(1 for status in statuses.values() if status == "unchanged"),
    }
    changed_count = len(changes["new"]) + len(changes["modified"]) + len(changes["moved_candidate"]) + len(deleted_paths)
    payload = {
        "inventory_version": 1,
        "root": str(root),
        "generatedAt": now_iso(),
        "statePath": str(state_path(root)),
        "previousStateFound": state_path(root).exists() and not no_cache,
        "requiresPlan": taxonomy_review or changed_count > 0,
        "changes": changes,
        "files": sorted(current, key=lambda item: item["path"]),
        "deletedFiles": [
            {
                "path": path,
                "previous": previous_files.get(path, {}),
            }
            for path in deleted_paths
        ],
        "agentResponsibilities": [
            "language",
            "taxonomy",
            "category boundary rules",
            "file classification",
            "related notes",
            "fragment membership",
            "merge decisions",
        ],
    }
    return ScanResult(payload=payload, current_paths=current_paths, statuses=statuses, previous_state=state)


def reorg_git_state(root: Path) -> dict[str, Any]:
    git = shutil.which("git")
    if git is None:
        return {"state": "git-unavailable", "clean": False, "details": "git command not found"}
    try:
        inside = subprocess.run(
            [git, "-C", str(root), "rev-parse", "--is-inside-work-tree"],
            capture_output=True,
            text=True,
            check=False,
        )
        if inside.returncode != 0 or inside.stdout.strip() != "true":
            return {"state": "not-git", "clean": False, "details": "vault is not inside a git work tree"}
        status = subprocess.run(
            [git, "-C", str(root), "status", "--short"],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as exc:
        return {"state": "git-error", "clean": False, "details": str(exc)}
    if status.returncode != 0:
        return {"state": "git-error", "clean": False, "details": status.stderr.strip()}
    dirty = status.stdout.strip()
    if dirty:
        return {"state": "dirty", "clean": False, "details": dirty}
    return {"state": "clean", "clean": True, "details": "git status --short is empty"}


def plan_hash(plan: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(plan, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def load_plan(path: Path) -> dict[str, Any]:
    try:
        return json.loads(read_text(path))
    except json.JSONDecodeError as exc:
        raise PlanError(f"invalid plan JSON: {exc}") from exc


def resolve_vault_path(root: Path, value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else root / path


def normalize_labels(plan: dict[str, Any]) -> dict[str, str]:
    labels = dict(DEFAULT_LABELS)
    raw = plan.get("labels", {})
    if isinstance(raw, dict):
        for key, value in raw.items():
            if isinstance(key, str) and isinstance(value, str) and value.strip():
                labels[key] = value.strip()
    return labels


def validate_taxonomy(plan: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]], list[dict[str, Any]], dict[str, dict[str, Any]]]:
    taxonomy = plan.get("taxonomy")
    if not isinstance(taxonomy, dict):
        raise PlanError("plan.taxonomy is required")
    raw_categories = taxonomy.get("categories", [])
    raw_collections = taxonomy.get("collections", [])
    if not isinstance(raw_categories, list) or not isinstance(raw_collections, list):
        raise PlanError("taxonomy.categories and taxonomy.collections must be arrays")

    categories: list[dict[str, Any]] = []
    category_by_id: dict[str, dict[str, Any]] = {}
    for raw in raw_categories:
        if not isinstance(raw, dict):
            raise PlanError("category must be an object")
        cid = safe_id(raw.get("id"), "category.id")
        if cid in category_by_id:
            raise PlanError(f"duplicate category id: {cid}")
        category = {
            "id": cid,
            "title": str(raw.get("title") or cid),
            "description": str(raw.get("description") or ""),
            "index_path": safe_rel_path(raw.get("index_path"), require_md=True),
            "destination_dir": safe_dir_path(raw.get("destination_dir") or raw.get("title") or cid),
            "related_category_ids": list(raw.get("related_category_ids") or []),
            "include_rules": [str(item) for item in raw.get("include_rules") or []],
            "exclude_rules": [str(item) for item in raw.get("exclude_rules") or []],
        }
        categories.append(category)
        category_by_id[cid] = category

    for category in categories:
        for related_id in category["related_category_ids"]:
            safe_id(related_id, "related_category_id")
            if related_id not in category_by_id:
                raise PlanError(f"unknown related_category_id: {related_id}")

    collections: list[dict[str, Any]] = []
    collection_by_id: dict[str, dict[str, Any]] = {}
    for raw in raw_collections:
        if not isinstance(raw, dict):
            raise PlanError("collection must be an object")
        collection_id = safe_id(raw.get("id"), "collection.id")
        if collection_id in collection_by_id:
            raise PlanError(f"duplicate collection id: {collection_id}")
        category_ids = [safe_id(item, "collection.category_id") for item in raw.get("category_ids") or []]
        for category_id in category_ids:
            if category_id not in category_by_id:
                raise PlanError(f"unknown collection category_id: {category_id}")
        collection = {
            "id": collection_id,
            "title": str(raw.get("title") or collection_id),
            "path": safe_rel_path(raw.get("path"), require_md=True),
            "description": str(raw.get("description") or ""),
            "category_ids": category_ids,
        }
        collections.append(collection)
        collection_by_id[collection_id] = collection

    return categories, category_by_id, collections, collection_by_id


def normalize_assignment(
    path: str,
    raw: dict[str, Any],
    category_by_id: dict[str, dict[str, Any]],
    collection_by_id: dict[str, dict[str, Any]],
    known_source_paths: set[str],
    deleted_paths: set[str],
) -> dict[str, Any]:
    category_id = safe_id(raw.get("category_id"), "file.category_id")
    if category_id not in category_by_id:
        raise PlanError(f"unknown category_id for {path}: {category_id}")
    secondary = [safe_id(item, "file.secondary_category_id") for item in raw.get("secondary_category_ids") or []]
    for category in secondary:
        if category not in category_by_id:
            raise PlanError(f"unknown secondary_category_id for {path}: {category}")
    related_paths = [safe_source_path(item) for item in raw.get("related_paths") or []]
    for related in related_paths:
        if related in deleted_paths or related not in known_source_paths:
            raise PlanError(f"unknown related_path for {path}: {related}")
    is_fragment = bool(raw.get("is_fragment", False))
    collection_id = raw.get("collection_id")
    if collection_id in {"", None}:
        collection_id = None
    if collection_id is not None:
        collection_id = safe_id(collection_id, "file.collection_id")
        if collection_id not in collection_by_id:
            raise PlanError(f"unknown collection_id for {path}: {collection_id}")
    if is_fragment and collection_id is None and collection_by_id:
        raise PlanError(f"fragment file requires collection_id: {path}")
    return {
        "category_id": category_id,
        "secondary_category_ids": secondary,
        "related_paths": sorted(set(related_paths)),
        "is_fragment": is_fragment,
        "collection_id": collection_id,
        "snippet": str(raw.get("snippet") or ""),
        "destination_name": safe_destination_name(raw.get("destination_name"), path),
        "move": bool(raw.get("move", False)),
    }


def merge_assignments(
    state: dict[str, Any],
    plan: dict[str, Any],
    category_by_id: dict[str, dict[str, Any]],
    collection_by_id: dict[str, dict[str, Any]],
    known_source_paths: set[str],
    deleted_paths: set[str],
) -> dict[str, dict[str, Any]]:
    assignments: dict[str, dict[str, Any]] = {
        safe_source_path(path): dict(value)
        for path, value in (state.get("assignments") or {}).items()
        if isinstance(value, dict)
    }
    for deleted in deleted_paths:
        assignments.pop(deleted, None)
    for assignment in assignments.values():
        assignment["related_paths"] = [
            path for path in assignment.get("related_paths", []) if path not in deleted_paths
        ]
    raw_files = plan.get("files") or {}
    if not isinstance(raw_files, dict):
        raise PlanError("plan.files must be an object")
    for path, raw in raw_files.items():
        source = safe_source_path(path)
        if not isinstance(raw, dict):
            raise PlanError(f"file assignment must be an object: {source}")
        assignments[source] = normalize_assignment(
            source,
            raw,
            category_by_id,
            collection_by_id,
            known_source_paths,
            deleted_paths,
        )
    return assignments


def validate_assignments(
    assignments: dict[str, dict[str, Any]],
    category_by_id: dict[str, dict[str, Any]],
    collection_by_id: dict[str, dict[str, Any]],
    known_source_paths: set[str],
    deleted_paths: set[str],
) -> None:
    for path, assignment in assignments.items():
        category_id = assignment.get("category_id")
        if category_id not in category_by_id:
            raise PlanError(f"assignment for {path} references unknown category_id: {category_id}")
        for secondary in assignment.get("secondary_category_ids", []):
            if secondary not in category_by_id:
                raise PlanError(f"assignment for {path} references unknown secondary_category_id: {secondary}")
        collection_id = assignment.get("collection_id")
        if collection_id and collection_id not in collection_by_id:
            raise PlanError(f"assignment for {path} references unknown collection_id: {collection_id}")
        for related in assignment.get("related_paths", []):
            if related in deleted_paths or related not in known_source_paths:
                raise PlanError(f"assignment for {path} references unknown related_path: {related}")


def validate_plan(root: Path, plan: dict[str, Any], command: str, move_root: str, scan: ScanResult) -> PlanContext:
    if plan.get("plan_version") != PLAN_VERSION:
        raise PlanError(f"plan_version must be {PLAN_VERSION}")
    scope = plan.get("scope")
    if not isinstance(scope, dict):
        raise PlanError("plan.scope is required")
    for key in ("changed_paths", "deleted_paths", "affected_paths"):
        if key not in scope or not isinstance(scope[key], list):
            raise PlanError(f"scope.{key} must be an array")
    changed_paths = {safe_source_path(item) for item in scope["changed_paths"]}
    deleted_paths = {safe_source_path(item) for item in scope["deleted_paths"]}
    affected_paths = {safe_source_path(item) for item in scope["affected_paths"]}
    full_rebuild = bool(scope.get("full_rebuild", False))
    taxonomy_changed = bool(scope.get("taxonomy_changed", False))

    expected_changed = {
        path for path, status in scan.statuses.items() if status in {"new", "modified", "moved_candidate"}
    }
    expected_deleted = set(scan.payload.get("changes", {}).get("deleted", []))
    if not changed_paths and not deleted_paths and not taxonomy_changed and not (plan.get("files") or {}):
        if expected_changed or expected_deleted:
            raise PlanError("no-op plan is invalid because scan reported changed or deleted files")
        home = plan.get("home") if isinstance(plan.get("home"), dict) else {"path": "Home.md", "title": "Home", "body": ""}
        return PlanContext(
            plan=plan,
            state=scan.previous_state,
            scan=scan,
            scope=scope,
            home=home,
            labels=normalize_labels(plan),
            categories=[],
            category_by_id={},
            collections=[],
            collection_by_id={},
            assignments=dict(scan.previous_state.get("assignments") or {}),
            deleted_paths=deleted_paths,
            touched_source_paths=set(),
        )

    unexpected_changed = changed_paths - expected_changed
    unexpected_deleted = deleted_paths - expected_deleted
    missing_changed = expected_changed - changed_paths
    missing_deleted = expected_deleted - deleted_paths
    if unexpected_changed:
        raise PlanError(f"scope.changed_paths contains unchanged or unknown paths: {sorted(unexpected_changed)}")
    if unexpected_deleted:
        raise PlanError(f"scope.deleted_paths contains paths not reported deleted by scan: {sorted(unexpected_deleted)}")
    if missing_changed:
        raise PlanError(f"scope.changed_paths missing scan changes: {sorted(missing_changed)}")
    if missing_deleted:
        raise PlanError(f"scope.deleted_paths missing scan deletes: {sorted(missing_deleted)}")

    home = plan.get("home")
    if not isinstance(home, dict):
        raise PlanError("plan.home is required")
    home = {
        "path": safe_rel_path(home.get("path") or "Home.md", require_md=True),
        "title": str(home.get("title") or "Home"),
        "body": str(home.get("body") or ""),
    }

    categories, category_by_id, collections, collection_by_id = validate_taxonomy(plan)
    labels = normalize_labels(plan)
    known_source_paths = set(scan.current_paths) | set(scan.previous_state.get("assignments", {})) | set(plan.get("files") or {})
    known_source_paths -= deleted_paths
    assignments = merge_assignments(
        scan.previous_state,
        plan,
        category_by_id,
        collection_by_id,
        known_source_paths,
        deleted_paths,
    )
    validate_assignments(assignments, category_by_id, collection_by_id, known_source_paths, deleted_paths)

    raw_files = plan.get("files") or {}
    allowed = changed_paths | affected_paths
    for path in raw_files:
        source = safe_source_path(path)
        if source not in scan.current_paths:
            raise PlanError(f"plan.files path does not exist in current vault: {source}")
        status = scan.statuses.get(source, "unknown")
        if status == "unchanged" and not full_rebuild and source not in allowed:
            raise PlanError(f"unchanged file is not in affected_paths/full_rebuild: {source}")

    for affected in affected_paths:
        if affected not in scan.current_paths and affected not in assignments:
            raise PlanError(f"unknown affected_path: {affected}")

    validate_merge_actions(plan, known_source_paths, deleted_paths)
    if command == "reorg":
        validate_destinations(root, scan, raw_files, category_by_id, move_root, full_rebuild, allowed)

    touched = set(raw_files) | affected_paths
    if full_rebuild:
        touched |= set(assignments)
    for path, assignment in (scan.previous_state.get("assignments") or {}).items():
        if any(related in deleted_paths for related in assignment.get("related_paths", [])):
            touched.add(path)

    return PlanContext(
        plan=plan,
        state=scan.previous_state,
        scan=scan,
        scope=scope,
        home=home,
        labels=labels,
        categories=categories,
        category_by_id=category_by_id,
        collections=collections,
        collection_by_id=collection_by_id,
        assignments=assignments,
        deleted_paths=deleted_paths,
        touched_source_paths={path for path in touched if path in scan.current_paths or path in assignments},
    )


def validate_merge_actions(plan: dict[str, Any], known_source_paths: set[str], deleted_paths: set[str]) -> None:
    raw_actions = plan.get("merge_actions") or []
    if not isinstance(raw_actions, list):
        raise PlanError("merge_actions must be an array")
    for action in raw_actions:
        if not isinstance(action, dict):
            raise PlanError("merge action must be an object")
        safe_rel_path(action.get("target_path"), require_md=True)
        mode = action.get("mode", "link_summary")
        if mode not in {"link_summary"}:
            raise PlanError(f"unsupported merge mode: {mode}")
        source_paths = action.get("source_paths")
        if not isinstance(source_paths, list) or not source_paths:
            raise PlanError("merge action source_paths must be a non-empty array")
        for source in source_paths:
            rel = safe_source_path(source)
            if rel in deleted_paths or rel not in known_source_paths:
                raise PlanError(f"unknown merge source_path: {rel}")


def planned_destination(source: str, assignment: dict[str, Any], category_by_id: dict[str, dict[str, Any]], move_root: str) -> str:
    category = category_by_id[assignment["category_id"]]
    destination_name = safe_destination_name(assignment.get("destination_name"), source)
    category_dir = category["destination_dir"]
    if move_root in {"", "."}:
        dest = PurePosixPath(category_dir) / destination_name
    else:
        root_dir = safe_dir_path(move_root)
        dest = PurePosixPath(root_dir) / category_dir / destination_name
    return dest.as_posix()


def validate_destinations(
    root: Path,
    scan: ScanResult,
    raw_files: dict[str, Any],
    category_by_id: dict[str, dict[str, Any]],
    move_root: str,
    full_rebuild: bool,
    allowed_paths: set[str],
) -> None:
    move_sources: set[str] = set()
    destinations: dict[str, str] = {}
    current_paths = set(scan.current_paths)
    for source, raw in raw_files.items():
        rel = safe_source_path(source)
        if rel not in current_paths:
            continue
        status = scan.statuses.get(rel, "unknown")
        wants_move = status != "unchanged" or full_rebuild or (rel in allowed_paths and bool(raw.get("move", False)))
        if status == "unchanged" and bool(raw.get("move", False)) and not full_rebuild and rel not in allowed_paths:
            raise PlanError(f"unchanged file move requires affected_paths/full_rebuild: {rel}")
        if not wants_move:
            continue
        category_id = safe_id(raw.get("category_id"), "file.category_id")
        if category_id not in category_by_id:
            raise PlanError(f"unknown category_id for destination: {category_id}")
        assignment = {
            "category_id": category_id,
            "destination_name": safe_destination_name(raw.get("destination_name"), rel),
        }
        dest = planned_destination(rel, assignment, category_by_id, move_root)
        if dest in destinations and destinations[dest] != rel:
            raise PlanError(f"destination collision: {dest}")
        if dest in current_paths and dest != rel and dest not in raw_files:
            raise PlanError(f"destination already exists: {dest}")
        if dest.split("/", 1)[0] in {".git", ".obsidian", ".trash", "node_modules", ".note-mentat", "Indexes", "Collections"}:
            raise PlanError(f"unsafe destination: {dest}")
        destinations[dest] = rel
        move_sources.add(rel)


def assignments_after_moves(assignments: dict[str, dict[str, Any]], move_map: dict[str, str]) -> dict[str, dict[str, Any]]:
    moved: dict[str, dict[str, Any]] = {}
    for path, assignment in assignments.items():
        next_path = move_map.get(path, path)
        next_assignment = dict(assignment)
        next_assignment["related_paths"] = sorted({move_map.get(rel, rel) for rel in assignment.get("related_paths", [])})
        moved[next_path] = next_assignment
    return moved


def collection_links_for_category(collections: list[dict[str, Any]], category_id: str) -> list[str]:
    return [collection["path"] for collection in collections if category_id in collection.get("category_ids", [])]


def render_home(ctx: PlanContext, assignments: dict[str, dict[str, Any]]) -> str:
    labels = ctx.labels
    category_lines = [
        f"- {wiki_link(category['index_path'], category['title'])}: {category['description']}"
        for category in ctx.categories
    ] or [f"- {labels['none']}"]
    collection_lines = [
        f"- {wiki_link(collection['path'], collection['title'])}: {collection['description']}"
        for collection in ctx.collections
    ] or [f"- {labels['none']}"]
    fragments = sum(1 for item in assignments.values() if item.get("is_fragment"))
    body = ctx.home["body"].strip()
    return f"""# {ctx.home['title']}

{body}

## {labels['categories']}

{chr(10).join(category_lines)}

## {labels['collections']}

{chr(10).join(collection_lines)}

## {labels['coverage']}

- {labels['source_notes']}: {len(assignments)}
- {labels['categories']}: {len(ctx.categories)}
- {labels['fragments']}: {fragments}
"""


def render_category_index(ctx: PlanContext, category: dict[str, Any], assignments: dict[str, dict[str, Any]]) -> str:
    labels = ctx.labels
    grouped = [
        (path, assignment)
        for path, assignment in assignments.items()
        if assignment.get("category_id") == category["id"]
        or category["id"] in assignment.get("secondary_category_ids", [])
    ]
    grouped.sort(key=lambda item: item[0])
    notes = [
        f"- {wiki_link(path)}: {assignment.get('snippet') or base_title(path)}"
        for path, assignment in grouped
        if not assignment.get("is_fragment")
    ] or [f"- {labels['none']}"]
    fragments = [
        f"- {wiki_link(path)}: {assignment.get('snippet') or base_title(path)}"
        for path, assignment in grouped
        if assignment.get("is_fragment")
    ] or [f"- {labels['none']}"]
    related = [
        f"- {wiki_link(ctx.category_by_id[item]['index_path'], ctx.category_by_id[item]['title'])}"
        for item in category.get("related_category_ids", [])
        if item in ctx.category_by_id
    ] or [f"- {labels['none']}"]
    collection_paths = collection_links_for_category(ctx.collections, category["id"])
    collection_lines = [f"- {wiki_link(path)}" for path in collection_paths] or [f"- {labels['none']}"]
    include_rules = [f"- {rule}" for rule in category.get("include_rules", [])] or [f"- {labels['none']}"]
    exclude_rules = [f"- {rule}" for rule in category.get("exclude_rules", [])] or [f"- {labels['none']}"]
    return f"""# {category['title']}

> {category['description']}

- {labels['home']}: {wiki_link(ctx.home['path'], ctx.home['title'])}
- {labels['source_notes']}: {len(grouped)}

## {labels['collections']}

{chr(10).join(collection_lines)}

## {labels['notes']}

{chr(10).join(notes)}

## {labels['fragments']}

{chr(10).join(fragments)}

## {labels['related_categories']}

{chr(10).join(related)}

## {labels['rules']}

### {labels['include_rules']}

{chr(10).join(include_rules)}

### {labels['exclude_rules']}

{chr(10).join(exclude_rules)}
"""


def render_collection(ctx: PlanContext, collection: dict[str, Any], assignments: dict[str, dict[str, Any]]) -> str:
    labels = ctx.labels
    group = [
        (path, assignment)
        for path, assignment in assignments.items()
        if assignment.get("is_fragment") and assignment.get("collection_id") == collection["id"]
    ]
    group.sort(key=lambda item: item[0])
    categories = [
        f"- {wiki_link(ctx.category_by_id[item]['index_path'], ctx.category_by_id[item]['title'])}"
        for item in collection.get("category_ids", [])
        if item in ctx.category_by_id
    ] or [f"- {labels['none']}"]
    if group:
        fragments = []
        for path, assignment in group:
            category = ctx.category_by_id[assignment["category_id"]]
            snippet = assignment.get("snippet") or base_title(path)
            fragments.append(
                f"""### {wiki_link(path)}

{snippet}

- {labels['index']}: {wiki_link(category['index_path'], category['title'])}
"""
            )
        fragment_body = "\n".join(fragments).rstrip()
    else:
        fragment_body = labels["none"]
    return f"""# {collection['title']}

> {collection['description']}

- {labels['home']}: {wiki_link(ctx.home['path'], ctx.home['title'])}
- {labels['fragments']}: {len(group)}

## {labels['categories']}

{chr(10).join(categories)}

## {labels['collected_fragments']}

{fragment_body}
"""


def render_related_block(ctx: PlanContext, path: str, assignment: dict[str, Any]) -> str:
    labels = ctx.labels
    category = ctx.category_by_id[assignment["category_id"]]
    lines = [
        f"- {labels['home']}: {wiki_link(ctx.home['path'], ctx.home['title'])}",
        f"- {labels['index']}: {wiki_link(category['index_path'], category['title'])}",
    ]
    secondary = [
        wiki_link(ctx.category_by_id[item]["index_path"], ctx.category_by_id[item]["title"])
        for item in assignment.get("secondary_category_ids", [])
        if item in ctx.category_by_id
    ]
    if secondary:
        lines.append(f"- {labels['secondary_indexes']}: {', '.join(secondary)}")
    collection_id = assignment.get("collection_id")
    if assignment.get("is_fragment") and collection_id in ctx.collection_by_id:
        collection = ctx.collection_by_id[collection_id]
        lines.append(f"- {labels['collection']}: {wiki_link(collection['path'], collection['title'])}")
    related = [wiki_link(rel) for rel in assignment.get("related_paths", []) if rel != path]
    if related:
        lines.append(f"- {labels['related_notes']}: {', '.join(related)}")
    return f"""## {labels['related_heading']}

{MARK_START}
{chr(10).join(lines)}
{MARK_END}
"""


def note_with_related(raw_text: str, related_block: str) -> str:
    body = strip_generated_blocks(raw_text).rstrip()
    if not body:
        return related_block
    return f"{body}\n\n{related_block}"


def render_generated_pages(ctx: PlanContext, assignments: dict[str, dict[str, Any]], apply: bool, changed: list[str]) -> None:
    write_text_if_changed(ctx_root(ctx), ctx.home["path"], render_home(ctx, assignments), apply, changed)
    for category in ctx.categories:
        write_text_if_changed(ctx_root(ctx), category["index_path"], render_category_index(ctx, category, assignments), apply, changed)
    for collection in ctx.collections:
        write_text_if_changed(ctx_root(ctx), collection["path"], render_collection(ctx, collection, assignments), apply, changed)


def ctx_root(ctx: PlanContext) -> Path:
    return Path(ctx.scan.payload["root"])


def apply_related_blocks(
    root: Path,
    ctx: PlanContext,
    assignments: dict[str, dict[str, Any]],
    apply: bool,
    changed: list[str],
    move_map: dict[str, str] | None = None,
) -> None:
    move_map = move_map or {}
    touched = {move_map.get(path, path) for path in ctx.touched_source_paths}
    for path in sorted(touched):
        assignment = assignments.get(path)
        if not assignment:
            continue
        absolute = root / path
        original_path = next((old for old, new in move_map.items() if new == path), path)
        original_absolute = root / original_path
        if not original_absolute.exists() and not absolute.exists():
            continue
        raw = read_text(original_absolute if original_absolute.exists() else absolute)
        raw = rewrite_moved_links(raw, move_map)
        next_text = note_with_related(raw, render_related_block(ctx, path, assignment))
        previous = read_text(absolute) if absolute.exists() else None
        if previous != next_text:
            changed.append(path)
            if apply:
                absolute.parent.mkdir(parents=True, exist_ok=True)
                absolute.write_text(next_text.rstrip("\n") + "\n", encoding="utf-8")
        if apply and original_path != path and original_absolute.exists():
            original_absolute.unlink()


def render_merge_actions(root: Path, ctx: PlanContext, assignments: dict[str, dict[str, Any]], apply: bool, changed: list[str]) -> None:
    for action in ctx.plan.get("merge_actions") or []:
        target = safe_rel_path(action["target_path"], require_md=True)
        source_paths = [safe_source_path(path) for path in action["source_paths"]]
        lines = []
        for source in source_paths:
            assignment = assignments.get(source, {})
            snippet = assignment.get("snippet") or base_title(source)
            lines.append(f"- {wiki_link(source)}: {snippet}")
        block = f"""{MERGE_START}
## {ctx.labels['merge_sources']}

{chr(10).join(lines)}
{MERGE_END}
"""
        absolute = root / target
        if absolute.exists():
            raw = read_text(absolute)
            if GENERATED_MERGE_RE.search(raw):
                next_text = GENERATED_MERGE_RE.sub("\n" + block + "\n", raw).rstrip("\n") + "\n"
            else:
                next_text = raw.rstrip("\n") + "\n\n" + block
        else:
            next_text = f"# {base_title(target)}\n\n{block}"
        write_text_if_changed(root, target, next_text, apply, changed)


def rewrite_moved_links(text: str, move_map: dict[str, str]) -> str:
    if not move_map:
        return text

    def wiki_repl(match: re.Match[str]) -> str:
        raw = match.group(1)
        parts = raw.split("|", 1)
        target = strip_anchor(parts[0].strip())
        suffix = ""
        if "#" in parts[0]:
            suffix = "#" + parts[0].split("#", 1)[1]
        normalized = target[:-3] if target.endswith(".md") else target
        replacement = None
        for old, new in move_map.items():
            old_no_ext = without_ext(old)
            if normalized == old_no_ext:
                replacement = without_ext(new)
                break
        if replacement is None:
            return match.group(0)
        next_target = replacement + suffix
        if len(parts) == 2:
            return f"[[{next_target}|{parts[1]}]]"
        return f"[[{next_target}]]"

    def markdown_repl(match: re.Match[str]) -> str:
        label = match.group(1)
        target = decode_link_target(strip_anchor(match.group(2)))
        anchor = ""
        if "#" in match.group(2):
            anchor = "#" + match.group(2).split("#", 1)[1]
        for old, new in move_map.items():
            if target == old:
                return f"[{label}]({new}{anchor})"
        return match.group(0)

    text = re.sub(r"\[\[([^\]]+)\]\]", wiki_repl, text)
    return re.sub(r"(?<!!)\[([^\]]+)\]\(([^)\s]+\.md(?:#[^)]+)?)\)", markdown_repl, text)


def rewrite_all_moved_links(root: Path, move_map: dict[str, str], apply: bool, changed: list[str]) -> None:
    if not move_map:
        return
    for absolute in walk_md(root, EXCLUDE_VALIDATION_DIRS):
        rel = rel_to_root(absolute, root)
        if rel in move_map and move_map[rel] != rel:
            continue
        raw = read_text(absolute)
        next_text = rewrite_moved_links(raw, move_map)
        if next_text != raw:
            changed.append(rel)
            if apply:
                absolute.write_text(next_text, encoding="utf-8")


def build_move_map(ctx: PlanContext, move_root: str) -> dict[str, str]:
    raw_files = ctx.plan.get("files") or {}
    full_rebuild = bool(ctx.scope.get("full_rebuild", False))
    affected = set(ctx.scope.get("affected_paths", []))
    move_map: dict[str, str] = {}
    for path, raw in raw_files.items():
        source = safe_source_path(path)
        if source not in ctx.scan.current_paths:
            continue
        status = ctx.scan.statuses.get(source, "unknown")
        wants_move = status != "unchanged" or full_rebuild or (source in affected and bool(raw.get("move", False)))
        if not wants_move:
            continue
        assignment = ctx.assignments[source]
        destination = planned_destination(source, assignment, ctx.category_by_id, move_root)
        move_map[source] = destination
    return move_map


def cleanup_empty_dirs(root: Path, apply: bool) -> list[str]:
    removed: list[str] = []
    if not apply:
        return removed
    for current, dirs, files in os.walk(root, topdown=False):
        path = Path(current)
        if path == root:
            continue
        rel = rel_to_root(path, root)
        parts = set(PurePosixPath(rel).parts)
        if parts & NEVER_REMOVE_DIRS:
            continue
        try:
            path.rmdir()
        except OSError:
            continue
        removed.append(rel)
    return sorted(removed)


def cleanup_broken_links(root: Path, apply: bool, changed: list[str]) -> list[dict[str, str]]:
    files = walk_md(root, EXCLUDE_VALIDATION_DIRS)
    existing_paths = {rel_to_root(path, root) for path in files}
    existing_no_ext, base_index = build_existing_indexes(existing_paths)
    removed: list[dict[str, str]] = []

    def wiki_visible(raw_target: str) -> str:
        parts = raw_target.split("|", 1)
        if len(parts) == 2 and parts[1].strip():
            return parts[1].strip()
        target = strip_anchor(parts[0].strip())
        return base_title(target) or target

    for absolute in files:
        rel = rel_to_root(absolute, root)
        raw = read_text(absolute)

        def wiki_repl(match: re.Match[str]) -> str:
            raw_target = match.group(1)
            target = raw_target.split("|", 1)[0].strip()
            if resolve_wiki_target(target, existing_paths, existing_no_ext, base_index):
                return match.group(0)
            visible = wiki_visible(raw_target)
            removed.append({"file": rel, "target": target, "text": visible})
            return visible

        def md_repl(match: re.Match[str]) -> str:
            label = match.group(1)
            target = match.group(2)
            if resolve_markdown_target(rel, target, existing_paths):
                return match.group(0)
            removed.append({"file": rel, "target": target, "text": label})
            return label

        next_text = re.sub(r"\[\[([^\]]+)\]\]", wiki_repl, raw)
        next_text = re.sub(r"(?<!!)\[([^\]]+)\]\(([^)\s]+\.md(?:#[^)]+)?)\)", md_repl, next_text)
        if next_text != raw:
            changed.append(rel)
            if apply:
                absolute.write_text(next_text, encoding="utf-8")
    return removed


def save_state(
    root: Path,
    ctx: PlanContext,
    assignments: dict[str, dict[str, Any]],
    max_chars: int,
    plan_digest: str,
    apply: bool,
) -> None:
    if not apply:
        return
    current_files = {}
    home_path = ctx.home.get("path", "Home.md")
    current_paths = set()
    for absolute in walk_source_md(root, home_path):
        rel = rel_to_root(absolute, root)
        current_paths.add(rel)
        raw = read_bytes(absolute)
        text = strip_generated_blocks(raw.decode("utf-8", errors="replace"))
        stat = absolute.stat()
        current_files[rel] = {
            "mtime_ns": stat.st_mtime_ns,
            "size": stat.st_size,
            "sha256": sha256_bytes(raw),
            "chars": len(text),
            "nonempty": sum(1 for line in text.splitlines() if line.strip()),
        }
    clean_assignments = {
        path: assignment
        for path, assignment in assignments.items()
        if path in current_paths
    }
    payload = {
        "version": STATE_VERSION,
        "root": str(root),
        "updatedAt": now_iso(),
        "maxChars": max_chars,
        "planHash": plan_digest,
        "home": ctx.home,
        "labels": ctx.labels,
        "taxonomy": {"categories": ctx.categories, "collections": ctx.collections},
        "assignments": clean_assignments,
        "files": current_files,
    }
    write_json(state_path(root), payload)


def command_scan(args: argparse.Namespace, root: Path) -> int:
    scan = build_scan(root, args.max_chars, args.taxonomy_review, args.no_cache)
    output = args.output
    if output:
        out_path = Path(output)
        if not out_path.is_absolute():
            out_path = root / out_path
        write_json(out_path, scan.payload)
    print(json.dumps(scan.payload, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


def no_op_summary(command: str, root: Path, plan: dict[str, Any]) -> dict[str, Any]:
    return {
        "mode": "no-op",
        "command": command,
        "root": str(root),
        "reason": "plan has no files, no deletes, and taxonomy_changed is false",
        "planHash": plan_hash(plan),
        "changedFiles": [],
        "changedFileCount": 0,
        "movedFiles": [],
        "movedFileCount": 0,
        "removedLinks": [],
        "removedDirs": [],
    }


def command_index(args: argparse.Namespace, root: Path) -> int:
    if not args.plan_file:
        raise PlanError("index requires --plan-file")
    scan = build_scan(root, args.max_chars, False, args.no_cache)
    plan = load_plan(resolve_vault_path(root, args.plan_file))
    ctx = validate_plan(root, plan, "index", args.move_root, scan)
    if not (plan.get("files") or {}) and not ctx.deleted_paths and not ctx.scope.get("taxonomy_changed", False):
        print(json.dumps(no_op_summary("index", root, plan), ensure_ascii=False, indent=2, sort_keys=True))
        return 0

    changed: list[str] = []
    render_generated_pages(ctx, ctx.assignments, args.apply, changed)
    apply_related_blocks(root, ctx, ctx.assignments, args.apply, changed)
    render_merge_actions(root, ctx, ctx.assignments, args.apply, changed)
    save_state(root, ctx, ctx.assignments, args.max_chars, plan_hash(plan), args.apply)
    summary = {
        "mode": "apply" if args.apply else "dry-run",
        "command": "index",
        "root": str(root),
        "requiresPlan": False,
        "sourceMarkdownFiles": len(ctx.assignments),
        "categories": len(ctx.categories),
        "collections": len(ctx.collections),
        "deletedPaths": sorted(ctx.deleted_paths),
        "changedFiles": sorted(set(changed)),
        "changedFileCount": len(set(changed)),
        "planHash": plan_hash(plan),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


def command_reorg(args: argparse.Namespace, root: Path) -> int:
    if not args.plan_file:
        raise PlanError("reorg requires --plan-file")
    if args.apply:
        git_state = reorg_git_state(root)
        if not git_state["clean"] and not args.confirm_reorg_risk:
            print(json.dumps({
                "error": "reorg_requires_confirmation",
                "root": str(root),
                "git": git_state,
                "action": "Commit or back up the vault, or get explicit user acceptance, then rerun with --confirm-reorg-risk.",
            }, ensure_ascii=False, indent=2, sort_keys=True), file=sys.stderr)
            return 3

    scan = build_scan(root, args.max_chars, False, args.no_cache)
    plan = load_plan(resolve_vault_path(root, args.plan_file))
    ctx = validate_plan(root, plan, "reorg", args.move_root, scan)
    if not (plan.get("files") or {}) and not ctx.deleted_paths and not ctx.scope.get("taxonomy_changed", False):
        print(json.dumps(no_op_summary("reorg", root, plan), ensure_ascii=False, indent=2, sort_keys=True))
        return 0

    move_map = build_move_map(ctx, args.move_root)
    assignments = assignments_after_moves(ctx.assignments, move_map)
    moved_files = [
        {"from": source, "to": dest}
        for source, dest in sorted(move_map.items())
        if source != dest
    ]
    moved_ctx = PlanContext(
        plan=ctx.plan,
        state=ctx.state,
        scan=ctx.scan,
        scope=ctx.scope,
        home=ctx.home,
        labels=ctx.labels,
        categories=ctx.categories,
        category_by_id=ctx.category_by_id,
        collections=ctx.collections,
        collection_by_id=ctx.collection_by_id,
        assignments=assignments,
        deleted_paths=ctx.deleted_paths,
        touched_source_paths={move_map.get(path, path) for path in ctx.touched_source_paths},
    )

    changed: list[str] = []
    render_generated_pages(moved_ctx, assignments, args.apply, changed)
    apply_related_blocks(root, moved_ctx, assignments, args.apply, changed, move_map)
    rewrite_all_moved_links(root, move_map, args.apply, changed)
    render_merge_actions(root, moved_ctx, assignments, args.apply, changed)
    removed_links = cleanup_broken_links(root, args.apply, changed) if args.apply else []
    removed_dirs = cleanup_empty_dirs(root, args.apply)
    save_state(root, moved_ctx, assignments, args.max_chars, plan_hash(plan), args.apply)

    summary = {
        "mode": "apply" if args.apply else "dry-run",
        "command": "reorg",
        "root": str(root),
        "sourceMarkdownFiles": len(assignments),
        "categories": len(ctx.categories),
        "collections": len(ctx.collections),
        "deletedPaths": sorted(ctx.deleted_paths),
        "changedFiles": sorted(set(changed)),
        "changedFileCount": len(set(changed)),
        "movedFiles": moved_files,
        "movedFileCount": len(moved_files),
        "removedLinks": removed_links,
        "removedLinkCount": len(removed_links),
        "removedDirs": removed_dirs,
        "removedDirCount": len(removed_dirs),
        "planHash": plan_hash(plan),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


def command_schedule(root: Path) -> int:
    print(json.dumps({
        "mode": "schedule",
        "root": str(root),
        "requiresScheduler": True,
        "action": "Use $note-mentat-schedule to set up, inspect, stop, or cancel scheduled indexing. Confirm schedule, cadence, and timezone before creating anything.",
        "recommendedPrompt": f"Use $note-mentat-schedule to set up scheduled indexing for {root}. Scheduled runs should use $note-mentat-index, run scan, create an agent plan only when required, apply indexing, validate links, and report the summary.",
    }, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


def main() -> int:
    args = parse_args()
    command = args.command
    if not args.root:
        print("Missing vault root.", file=sys.stderr)
        return 2
    root = Path(args.root).resolve()
    try:
        if command == "scan":
            return command_scan(args, root)
        if command == "index":
            return command_index(args, root)
        if command == "reorg":
            return command_reorg(args, root)
        if command == "schedule":
            return command_schedule(root)
    except PlanError as exc:
        print(json.dumps({"error": "plan_validation_failed", "details": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

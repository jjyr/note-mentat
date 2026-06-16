#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


CACHE_VERSION = 1
MARK_START = "<!-- note-mentat:related:start -->"
MARK_END = "<!-- note-mentat:related:end -->"
GENERATED_BLOCK_RE = re.compile(
    r"\n*## (?:Related|关联)\n\n"
    r"<!-- (?:note-mentat|vault-organizer):related:start -->"
    r"[\s\S]*?"
    r"<!-- (?:note-mentat|vault-organizer):related:end -->\n*",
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
    "apple",
    "index",
    "related",
    "home",
    "collection",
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

DEFAULT_THEMES = [
    {
        "id": "ideas",
        "title": "Ideas",
        "file": "Indexes/Ideas.md",
        "aggregate": "Collections/Idea Fragments.md",
        "description": "Raw concepts, brainstorms, designs, and creative seeds.",
        "keywords": ["idea", "ideas", "concept", "brainstorm", "prototype", "mvp"],
        "related": ["projects", "writing", "games"],
    },
    {
        "id": "games",
        "title": "Games",
        "file": "Indexes/Games.md",
        "aggregate": "Collections/Game Fragments.md",
        "description": "Game concepts, mechanics, prototypes, levels, and design experiments.",
        "keywords": ["game", "games", "gamedev", "mechanic", "level", "rogue", "tower defense", "card", "chess", "puzzle", "board game"],
        "related": ["ideas", "projects", "writing"],
    },
    {
        "id": "ai",
        "title": "AI and Automation",
        "file": "Indexes/AI and Automation.md",
        "aggregate": "Collections/AI Fragments.md",
        "description": "AI tools, agents, LLM workflows, automation, and human-AI collaboration.",
        "keywords": ["ai", "agent", "agents", "agentic", "llm", "model", "automation", "workflow", "codex", "claude", "openai", "prompt"],
        "related": ["projects", "technical", "ideas"],
    },
    {
        "id": "projects",
        "title": "Projects",
        "file": "Indexes/Projects.md",
        "aggregate": "Collections/Project Fragments.md",
        "description": "Projects, products, tools, roadmaps, and implementation notes.",
        "keywords": ["project", "projects", "tool", "product", "roadmap", "todo", "task", "workflow", "launch"],
        "related": ["technical", "ideas", "ai"],
    },
    {
        "id": "technical",
        "title": "Technical",
        "file": "Indexes/Technical.md",
        "aggregate": "Collections/Technical Fragments.md",
        "description": "Engineering, programming, debugging, protocols, systems, and research.",
        "keywords": ["code", "debug", "bug", "api", "protocol", "system", "server", "client", "repo", "rust", "go", "python", "database", "error"],
        "related": ["projects", "work", "ai"],
    },
    {
        "id": "work",
        "title": "Work",
        "file": "Indexes/Work.md",
        "aggregate": "Collections/Work Fragments.md",
        "description": "Work logs, meetings, plans, task lists, and operational notes.",
        "keywords": ["work", "meeting", "devlog", "log", "status", "plan", "planning", "review", "standup"],
        "related": ["projects", "technical"],
    },
    {
        "id": "finance",
        "title": "Finance",
        "file": "Indexes/Finance.md",
        "aggregate": "Collections/Finance Fragments.md",
        "description": "Investing, markets, crypto, accounting, and financial observations.",
        "keywords": ["finance", "stock", "stocks", "market", "investment", "investing", "crypto", "eth", "btc", "money", "tax", "accounting", "bank"],
        "related": ["projects", "personal"],
    },
    {
        "id": "personal",
        "title": "Personal",
        "file": "Indexes/Personal.md",
        "aggregate": "Collections/Personal Fragments.md",
        "description": "Life admin, travel, health, documents, errands, and private notes.",
        "keywords": ["personal", "travel", "trip", "health", "medical", "visa", "passport", "family", "home", "appointment", "admin"],
        "related": ["finance", "writing"],
    },
    {
        "id": "writing",
        "title": "Writing",
        "file": "Indexes/Writing.md",
        "aggregate": "Collections/Writing Fragments.md",
        "description": "Essays, reflections, drafts, publishing ideas, and thinking notes.",
        "keywords": ["writing", "essay", "draft", "thought", "reflection", "story", "article", "tweet", "post", "journal"],
        "related": ["ideas", "personal", "ai"],
    },
    {
        "id": "reference",
        "title": "Reference",
        "file": "Indexes/Reference.md",
        "aggregate": "Collections/Reference Fragments.md",
        "description": "Collected references, resources, reading notes, and reusable knowledge.",
        "keywords": ["reference", "resource", "reading", "book", "paper", "link", "quote", "research"],
        "related": ["technical", "writing"],
    },
    {
        "id": "misc",
        "title": "Misc",
        "file": "Indexes/Misc.md",
        "aggregate": "Collections/Misc Fragments.md",
        "description": "Notes that do not yet fit a stronger topic.",
        "keywords": [],
        "related": ["ideas", "writing"],
    },
]

DEFAULT_THEMES_ZH = [
    {
        "id": "ideas",
        "title": "想法",
        "file": "Indexes/想法.md",
        "aggregate": "Collections/想法碎片.md",
        "description": "原始概念、脑暴、设计草稿和创意种子。",
        "keywords": ["想法", "点子", "概念", "脑暴", "原型", "mvp", "idea", "prototype"],
        "related": ["projects", "writing", "games"],
    },
    {
        "id": "games",
        "title": "游戏设计",
        "file": "Indexes/游戏设计.md",
        "aggregate": "Collections/游戏碎片.md",
        "description": "游戏概念、机制、原型、关卡和设计实验。",
        "keywords": ["游戏", "机制", "关卡", "肉鸽", "塔防", "卡牌", "棋", "拼图", "game", "rogue", "gamedev"],
        "related": ["ideas", "projects", "writing"],
    },
    {
        "id": "ai",
        "title": "AI 与自动化",
        "file": "Indexes/AI 与自动化.md",
        "aggregate": "Collections/AI 碎片.md",
        "description": "AI 工具、Agent、LLM 工作流、自动化和人机协作。",
        "keywords": ["ai", "agent", "智能体", "llm", "模型", "自动化", "workflow", "codex", "claude", "prompt"],
        "related": ["projects", "technical", "ideas"],
    },
    {
        "id": "projects",
        "title": "项目",
        "file": "Indexes/项目.md",
        "aggregate": "Collections/项目碎片.md",
        "description": "项目、产品、工具、路线图和实现笔记。",
        "keywords": ["项目", "工具", "产品", "路线图", "todo", "任务", "workflow", "project", "tool"],
        "related": ["technical", "ideas", "ai"],
    },
    {
        "id": "technical",
        "title": "技术",
        "file": "Indexes/技术.md",
        "aggregate": "Collections/技术碎片.md",
        "description": "工程、编程、调试、协议、系统和技术研究。",
        "keywords": ["代码", "调试", "bug", "api", "协议", "系统", "服务", "客户端", "repo", "rust", "go", "python", "数据库", "error"],
        "related": ["projects", "work", "ai"],
    },
    {
        "id": "work",
        "title": "工作",
        "file": "Indexes/工作.md",
        "aggregate": "Collections/工作碎片.md",
        "description": "工作日志、会议、计划、任务列表和运营记录。",
        "keywords": ["工作", "会议", "日志", "devlog", "状态", "计划", "review", "standup", "work"],
        "related": ["projects", "technical"],
    },
    {
        "id": "finance",
        "title": "金融",
        "file": "Indexes/金融.md",
        "aggregate": "Collections/金融碎片.md",
        "description": "投资、市场、Crypto、记账和金融观察。",
        "keywords": ["金融", "股票", "市场", "投资", "crypto", "eth", "btc", "钱", "税", "记账", "银行", "stock"],
        "related": ["projects", "personal"],
    },
    {
        "id": "personal",
        "title": "个人事务",
        "file": "Indexes/个人事务.md",
        "aggregate": "Collections/个人事务碎片.md",
        "description": "生活行政、旅行、健康、文档、预约和私人事项。",
        "keywords": ["个人", "旅行", "健康", "医疗", "签证", "护照", "家庭", "预约", "生活", "personal", "travel"],
        "related": ["finance", "writing"],
    },
    {
        "id": "writing",
        "title": "写作",
        "file": "Indexes/写作.md",
        "aggregate": "Collections/写作碎片.md",
        "description": "文章、随笔、草稿、发布想法和思考记录。",
        "keywords": ["写作", "文章", "草稿", "思考", "随笔", "故事", "推特", "journal", "writing"],
        "related": ["ideas", "personal", "ai"],
    },
    {
        "id": "reference",
        "title": "参考",
        "file": "Indexes/参考.md",
        "aggregate": "Collections/参考碎片.md",
        "description": "参考资料、资源、阅读笔记和可复用知识。",
        "keywords": ["参考", "资源", "阅读", "书", "论文", "链接", "引用", "研究", "reference"],
        "related": ["technical", "writing"],
    },
    {
        "id": "misc",
        "title": "杂项",
        "file": "Indexes/杂项.md",
        "aggregate": "Collections/杂项碎片.md",
        "description": "暂时无法归入强主题的笔记。",
        "keywords": [],
        "related": ["ideas", "writing"],
    },
]

LABELS = {
    "en": {
        "home_title": "Home",
        "home_quote": "Vault overview and index. Generated by Note Mentat.",
        "home_body": "This vault is organized non-destructively. Source notes remain in place. Indexes and collections provide structure, backlinks, and a path for promoting fragments into larger notes.",
        "content_map": "Content Map",
        "fragment_collections": "Fragment Collections",
        "organization_rules": "Organization Rules",
        "rule_new": "New notes should link to the closest topic index.",
        "rule_short": "Short notes should link to their fragment collection.",
        "rule_mature": "Mature fragments can be expanded into standalone notes.",
        "rule_sensitive": "Sensitive notes should be linked, not copied.",
        "coverage": "Coverage",
        "source_markdown_files": "Source Markdown files",
        "topic_indexes": "Topic indexes",
        "short_fragments": "Short fragments",
        "home": "Home",
        "fragment_collection": "Fragment collection",
        "notes": "Notes",
        "main_notes": "Main Notes",
        "fragments": "Fragments",
        "related_indexes": "Related Indexes",
        "none": "None yet.",
        "fragment_overview": "Fragment Overview",
        "fragment_overview_file": "Collections/Fragment Overview.md",
        "fragment_overview_quote": "Entry point for all short-note collections.",
        "fragment_notes": "Fragment notes",
        "collections": "Collections",
        "promotion_rule": "Promotion Rule",
        "promotion_expand": "Expand mature fragments into full notes.",
        "promotion_keep": "Keep one-line ideas in collections.",
        "promotion_sensitive": "Link sensitive notes without copying their content.",
        "short_collection_quote": "Short notes are collected here first. Original notes are preserved.",
        "indexes": "Indexes",
        "collected_fragments": "Collected Fragments",
        "index": "Index",
        "related": "Related",
        "related_index_line": "Related indexes",
        "collection": "Collection",
        "nearby": "Nearby notes",
        "sensitive_snippet": "Sensitive or private note: link only; snippet not copied.",
    },
    "zh": {
        "home_title": "Home",
        "home_quote": "Vault 总览和索引。由 Note Mentat 生成。",
        "home_body": "这个 vault 使用非破坏方式整理。原始笔记保留原位，索引页和聚合页提供结构、反向链接，以及把碎片升级成长文的路径。",
        "content_map": "内容地图",
        "fragment_collections": "短碎片聚合",
        "organization_rules": "整理规则",
        "rule_new": "新笔记应链接到最接近的主题索引。",
        "rule_short": "短笔记应链接到对应碎片聚合页。",
        "rule_mature": "成熟碎片可以扩写成独立长文。",
        "rule_sensitive": "敏感笔记只链接，不复制正文。",
        "coverage": "当前覆盖",
        "source_markdown_files": "原始 Markdown 文件",
        "topic_indexes": "主题索引",
        "short_fragments": "短碎片",
        "home": "Home",
        "fragment_collection": "短碎片聚合",
        "notes": "笔记数",
        "main_notes": "主体笔记",
        "fragments": "短碎片",
        "related_indexes": "相关索引",
        "none": "暂无。",
        "fragment_overview": "短碎片总览",
        "fragment_overview_file": "Collections/短碎片总览.md",
        "fragment_overview_quote": "所有短碎片聚合页的入口。",
        "fragment_notes": "短碎片数",
        "collections": "聚合页",
        "promotion_rule": "后续处理规则",
        "promotion_expand": "成熟碎片扩写成完整笔记。",
        "promotion_keep": "一句话想法继续保留在聚合页。",
        "promotion_sensitive": "敏感笔记只链接，不复制正文。",
        "short_collection_quote": "短笔记先集中在这里。原始笔记仍保留。",
        "indexes": "对应索引",
        "collected_fragments": "汇总",
        "index": "主题",
        "related": "关联",
        "related_index_line": "相关主题",
        "collection": "聚合",
        "nearby": "相似笔记",
        "sensitive_snippet": "私人/敏感信息：只保留原文链接，不复制正文。",
    },
}


@dataclass
class Note:
    rel: str
    original_rel: str
    absolute: Path
    original_absolute: Path
    mtime_ns: int
    size: int
    text: str | None = None
    chars: int = 0
    nonempty: int = 0
    primary: str = "misc"
    secondary: list[str] = field(default_factory=list)
    short: bool = False
    tokens: list[str] = field(default_factory=list)
    snippet_text: str = ""
    sensitive: bool = False
    cached_related_block: str = ""
    analysis_from_cache: bool = False


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Organize Markdown note vaults.")
    parser.add_argument(
        "command",
        nargs="?",
        default="index",
        choices=["index", "reorg", "schedule", "rebuild", "reorganize", "setup"],
    )
    parser.add_argument("root", nargs="?")
    parser.add_argument("--config")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--move-root", default=".")
    parser.add_argument(
        "--confirm-reorg-risk",
        action="store_true",
        help="Allow reorg apply when the vault is dirty or not under git. Use only after explicit user confirmation.",
    )
    parser.add_argument("--language", choices=["auto", "en", "zh"], default="auto")
    parser.add_argument(
        "--max-chars",
        type=int,
        default=0,
        help="Maximum body characters used for token extraction and classification. 0 means full note.",
    )
    parser.add_argument("--no-cache", action="store_true")
    return parser.parse_args()


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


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


def write_text_if_changed(root: Path, rel: str, content: str, apply: bool, changed: list[str]) -> bool:
    normalized = content.rstrip("\n") + "\n"
    absolute = root / rel
    previous = None
    if absolute.exists():
        previous = read_text(absolute)
    if previous == normalized:
        return False
    changed.append(rel)
    if apply:
        absolute.parent.mkdir(parents=True, exist_ok=True)
        absolute.write_text(normalized, encoding="utf-8")
    return True


def walk_md(root: Path, exclude_dirs: set[str]) -> list[Path]:
    out: list[Path] = []
    for current, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in exclude_dirs]
        for file in files:
            if file.endswith(".md"):
                out.append(Path(current) / file)
    return sorted(out)


def strip_generated_block(text: str) -> str:
    return GENERATED_BLOCK_RE.sub("", text)


def without_ext(rel: str) -> str:
    return rel[:-3] if rel.endswith(".md") else rel


def base_title(rel: str) -> str:
    return Path(rel).stem


def wiki_link(rel: str, alias: str | None = None) -> str:
    alias = alias or base_title(rel)
    target = without_ext(rel)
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


def token_source(note: Note, max_chars: int) -> str:
    body = note.text or ""
    if max_chars > 0:
        body = body[:max_chars]
    return f"{note.rel}\n{body}".lower()


def extract_tokens(note: Note, max_chars: int) -> list[str]:
    source = token_source(note, max_chars)
    raw = re.findall(r"[^\W_][\w-]{1,40}", source, flags=re.UNICODE)
    tokens: set[str] = set()
    for token in raw:
        cleaned = token.strip("-_")
        if len(cleaned) < 2 or cleaned in STOPWORDS:
            continue
        tokens.add(cleaned)
        cjk = "".join(ch for ch in cleaned if is_cjk(ch))
        if len(cjk) >= 4:
            for i in range(len(cjk) - 1):
                tokens.add(cjk[i : i + 2])
    tokens.add(f"theme:{note.primary}")
    for item in note.secondary:
        tokens.add(f"theme:{item}")
    return sorted(tokens)


def sensitive_note(rel: str, text: str) -> bool:
    haystack = f"{rel}\n{text}".lower()
    return any(term in haystack for term in SENSITIVE_TERMS)


def make_snippet(note: Note, labels: dict[str, str], max_len: int = 140) -> str:
    if note.sensitive:
        return labels["sensitive_snippet"]
    value = first_useful_line(note.text or "") or base_title(note.rel)
    return value[:max_len] + "..." if len(value) > max_len else value


def score_theme(note: Note, theme: dict[str, Any], max_chars: int) -> int:
    body = note.text or ""
    if max_chars > 0:
        body = body[:max_chars]
    haystack = f"{note.rel}\n{body}".lower()
    score = 0
    top_dir = note.rel.split("/")[0].lower()
    if top_dir == theme["id"] or top_dir == theme["title"].lower():
        score += 12
    for keyword in theme.get("keywords", []):
        keyword = keyword.lower()
        if keyword in haystack:
            score += 6 if keyword in note.rel.lower() else 2
    return score


def classify(note: Note, themes: list[dict[str, Any]], max_chars: int) -> tuple[str, list[str]]:
    misc = next((theme for theme in themes if theme["id"] == "misc"), themes[-1])
    best = misc
    best_score = -1
    scores: dict[str, int] = {}
    for theme in themes:
        score = score_theme(note, theme, max_chars)
        scores[theme["id"]] = score
        if score > best_score:
            best = theme
            best_score = score
    secondary = [
        theme["id"]
        for theme in themes
        if theme["id"] != best["id"] and scores[theme["id"]] >= max(4, best_score - 3)
    ][:3]
    return best["id"], secondary


def config_hash(config: dict[str, Any], max_chars: int, language: str) -> str:
    payload = json.dumps(
        {
            "cache_version": CACHE_VERSION,
            "themes": config["themes"],
            "home": config["home"],
            "max_chars": max_chars,
            "language": language,
        },
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def language_signal(text: str, max_chars: int) -> tuple[int, int]:
    han = 0
    latin = 0
    seen = 0
    for char in text:
        if char.isascii() and char.isalpha():
            latin += 1
        elif is_cjk(char):
            han += 1
        seen += 1
        if seen >= max_chars:
            break
    return han, latin


def language_from_text(text: str, max_chars: int) -> str | None:
    han, latin = language_signal(text, max_chars)
    if not han and not latin:
        return None
    if han > latin:
        return "zh"
    if latin > han:
        return "en"
    return None


def detect_language(root: Path, max_chars: int = 500_000) -> str:
    home = root / "Home.md"
    if home.exists():
        try:
            home_language = language_from_text(read_text(home), max_chars)
        except OSError:
            home_language = None
        if home_language:
            return home_language

    filenames = "\n".join(
        str(path.relative_to(root)).replace(os.sep, "/")
        for path in walk_md(root, EXCLUDE_SOURCE_DIRS)
        if path.name != "Home.md"
    )
    filename_language = language_from_text(filenames, max_chars)
    return filename_language or "en"


def load_config(root: Path, config_path: str | None, language: str) -> dict[str, Any]:
    if not config_path:
        return {"home": "Home.md", "themes": DEFAULT_THEMES_ZH if language == "zh" else DEFAULT_THEMES}
    absolute = Path(config_path)
    if not absolute.is_absolute():
        absolute = root / absolute
    parsed = json.loads(read_text(absolute))
    if not parsed.get("themes"):
        raise ValueError("Config must include a non-empty themes array.")
    return {"home": parsed.get("home", "Home.md"), "themes": parsed["themes"]}


def load_cache(root: Path) -> dict[str, Any]:
    path = root / ".note-mentat" / "cache.json"
    if not path.exists():
        return {"version": CACHE_VERSION, "notes": {}}
    try:
        data = json.loads(read_text(path))
    except json.JSONDecodeError:
        return {"version": CACHE_VERSION, "notes": {}}
    if data.get("version") != CACHE_VERSION:
        return {"version": CACHE_VERSION, "notes": {}}
    return data


def save_cache(root: Path, cache: dict[str, Any], apply: bool) -> None:
    if not apply:
        return
    cache_dir = root / ".note-mentat"
    cache_dir.mkdir(parents=True, exist_ok=True)
    (cache_dir / "cache.json").write_text(
        json.dumps(cache, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def cache_entry_valid(entry: dict[str, Any] | None, stat: os.stat_result, cfg_hash: str) -> bool:
    if not entry:
        return False
    return (
        entry.get("mtime_ns") == stat.st_mtime_ns
        and entry.get("size") == stat.st_size
        and entry.get("config_hash") == cfg_hash
    )


def note_from_cache(rel: str, absolute: Path, stat: os.stat_result, entry: dict[str, Any]) -> Note:
    return Note(
        rel=rel,
        original_rel=rel,
        absolute=absolute,
        original_absolute=absolute,
        mtime_ns=stat.st_mtime_ns,
        size=stat.st_size,
        chars=entry["chars"],
        nonempty=entry["nonempty"],
        primary=entry["primary"],
        secondary=list(entry.get("secondary", [])),
        short=entry["short"],
        tokens=list(entry.get("tokens", [])),
        snippet_text=entry.get("snippet_text", ""),
        sensitive=entry.get("sensitive", False),
        cached_related_block=entry.get("related_block", ""),
        analysis_from_cache=True,
    )


def analyze_note(absolute: Path, rel: str, themes: list[dict[str, Any]], max_chars: int, labels: dict[str, str]) -> Note:
    raw = read_text(absolute)
    text = strip_generated_block(raw)
    lines = text.splitlines()
    note = Note(
        rel=rel,
        original_rel=rel,
        absolute=absolute,
        original_absolute=absolute,
        mtime_ns=absolute.stat().st_mtime_ns,
        size=absolute.stat().st_size,
        text=text,
        chars=len(text),
        nonempty=sum(1 for line in lines if line.strip()),
    )
    note.primary, note.secondary = classify(note, themes, max_chars)
    note.short = note.nonempty < 5 or note.chars < 300
    note.sensitive = sensitive_note(note.rel, text)
    note.snippet_text = make_snippet(note, labels)
    note.tokens = extract_tokens(note, max_chars)
    return note


def note_to_cache_entry(note: Note, cfg_hash: str, related_block: str = "") -> dict[str, Any]:
    return {
        "mtime_ns": note.mtime_ns,
        "size": note.size,
        "config_hash": cfg_hash,
        "chars": note.chars,
        "nonempty": note.nonempty,
        "primary": note.primary,
        "secondary": note.secondary,
        "short": note.short,
        "tokens": note.tokens,
        "snippet_text": note.snippet_text,
        "sensitive": note.sensitive,
        "related_block": related_block,
        "indexed_at": int(time.time()),
    }


def similarity(a: Note, b: Note) -> float:
    at = set(a.tokens)
    bt = set(b.tokens)
    if not at or not bt:
        return 0.0
    shared = 0
    for token in at:
        if token in bt:
            shared += 3 if token.startswith("theme:") else 1
    if shared == 0:
        return 0.0
    return shared / math.sqrt(len(at) * len(bt))


def build_nearby(notes: list[Note]) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    for note in notes:
        ranked = [
            (other.rel, similarity(note, other))
            for other in notes
            if other.rel != note.rel
        ]
        result[note.rel] = [
            rel
            for rel, score in sorted(ranked, key=lambda item: (-item[1], item[0]))
            if score > 0
        ][:3]
    return result


def section_list(notes: list[Note], labels: dict[str, str]) -> str:
    if not notes:
        return f"- {labels['none']}"
    return "\n".join(f"- {wiki_link(note.rel)}: {note.snippet_text}" for note in notes)


def safe_segment(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    value = re.sub(r"[^\w .-]+", "-", normalized, flags=re.UNICODE)
    value = re.sub(r"\s+", " ", value)
    value = re.sub(r"-+", "-", value).strip(" .-")
    return (value[:80] or "Untitled")


def plan_moves(notes: list[Note], theme_by_id: dict[str, dict[str, Any]], move_root: str) -> dict[str, str]:
    used: dict[str, str] = {}
    move_map: dict[str, str] = {}
    root = Path(move_root)
    for note in notes:
        theme = theme_by_id[note.primary]
        ext = Path(note.rel).suffix or ".md"
        name = Path(note.rel).stem
        directory = root / safe_segment(theme["title"])
        candidate = str(directory / f"{safe_segment(name)}{ext}")
        if move_root in {"", "."}:
            candidate = str(Path(safe_segment(theme["title"])) / f"{safe_segment(name)}{ext}")
        candidate = candidate.replace(os.sep, "/")
        if candidate == note.rel:
            move_map[note.rel] = note.rel
            used[candidate] = note.rel
            continue
        if candidate in used and used[candidate] != note.rel:
            parent_hint = safe_segment(str(Path(note.rel).parent).replace("/", " "))
            candidate = str(directory / f"{safe_segment(name)} - {parent_hint}{ext}").replace(os.sep, "/")
        base = candidate[: -len(ext)]
        counter = 2
        while candidate in used and used[candidate] != note.rel:
            candidate = f"{base} {counter}{ext}"
            counter += 1
        used[candidate] = note.rel
        move_map[note.rel] = candidate
    return move_map


def rewrite_moved_links(text: str, move_map: dict[str, str]) -> str:
    next_text = text
    for old_rel, new_rel in move_map.items():
        if old_rel == new_rel:
            continue
        old_target = re.escape(without_ext(old_rel))
        new_target = without_ext(new_rel)
        next_text = re.sub(rf"\[\[{old_target}(?=[\]|#])", f"[[{new_target}", next_text)
        next_text = re.sub(rf"\]\({re.escape(old_rel)}(?=[)#])", f"]({new_rel}", next_text)
    return next_text


def generated_link_stats(root: Path, config: dict[str, Any], labels: dict[str, str]) -> tuple[int, int, list[dict[str, str]]]:
    files = walk_md(root, EXCLUDE_VALIDATION_DIRS)
    existing_no_ext = {str(path.relative_to(root)).replace(os.sep, "/")[:-3] for path in files}
    existing_base = {path.stem for path in files}
    existing_no_ext.add(without_ext(config["home"]))
    existing_base.add(base_title(config["home"]))
    existing_no_ext.add(without_ext(labels["fragment_overview_file"]))
    existing_base.add(base_title(labels["fragment_overview_file"]))
    for theme in config["themes"]:
        existing_no_ext.add(without_ext(theme["file"]))
        existing_base.add(base_title(theme["file"]))
        existing_no_ext.add(without_ext(theme["aggregate"]))
        existing_base.add(base_title(theme["aggregate"]))

    generated_links = 0
    markdown_with_no_wiki = 0
    broken: list[dict[str, str]] = []
    for absolute in files:
        rel = str(absolute.relative_to(root)).replace(os.sep, "/")
        text = read_text(absolute)
        links = [match.group(1).strip() for match in re.finditer(r"\[\[([^\]|#]+)(?:#[^\]|]+)?(?:\|[^\]]+)?\]\]", text)]
        if not links:
            markdown_with_no_wiki += 1
        for target in links:
            if target == without_ext(config["home"]) or target.startswith("Indexes/") or target.startswith("Collections/"):
                generated_links += 1
                exists = target in existing_no_ext if "/" in target else target in existing_base
                if not exists:
                    broken.append({"rel": rel, "target": target})
    return generated_links, markdown_with_no_wiki, broken


def build_related_block(
    note: Note,
    theme_by_id: dict[str, dict[str, Any]],
    config: dict[str, Any],
    labels: dict[str, str],
    nearby: dict[str, list[str]],
) -> str:
    theme = theme_by_id[note.primary]
    lines = [
        f"- {labels['home']}: {wiki_link(config['home'], labels['home'])}",
        f"- {labels['index']}: {wiki_link(theme['file'], theme['title'])}",
    ]
    secondaries = [
        wiki_link(theme_by_id[item]["file"], theme_by_id[item]["title"])
        for item in note.secondary
        if item in theme_by_id
    ]
    if secondaries:
        lines.append(f"- {labels['related_index_line']}: {', '.join(secondaries)}")
    if note.short:
        lines.append(f"- {labels['collection']}: {wiki_link(theme['aggregate'], base_title(theme['aggregate']))}")
    close = nearby.get(note.rel, [])
    if close:
        lines.append(f"- {labels['nearby']}: {', '.join(wiki_link(rel) for rel in close)}")
    return f"""## {labels['related']}

{MARK_START}
{chr(10).join(lines)}
{MARK_END}
"""


def build_outputs(
    root: Path,
    notes: list[Note],
    config: dict[str, Any],
    theme_by_id: dict[str, dict[str, Any]],
    labels: dict[str, str],
    apply: bool,
    changed: list[str],
) -> None:
    notes_by_theme: dict[str, list[Note]] = {theme["id"]: [] for theme in config["themes"]}
    for note in notes:
        notes_by_theme.setdefault(note.primary, []).append(note)
    for group in notes_by_theme.values():
        group.sort(key=lambda note: note.rel)

    for theme in config["themes"]:
        group = notes_by_theme.get(theme["id"], [])
        long_notes = [note for note in group if not note.short]
        short_notes = [note for note in group if note.short]
        related = "\n".join(
            f"- {wiki_link(theme_by_id[item]['file'], theme_by_id[item]['title'])}"
            for item in theme.get("related", [])
            if item in theme_by_id
        ) or f"- {labels['none']}"
        content = f"""# {theme['title']}

> {theme['description']}

- {labels['home']}: {wiki_link(config['home'], labels['home'])}
- {labels['fragment_collection']}: {wiki_link(theme['aggregate'], base_title(theme['aggregate']))}
- {labels['notes']}: {len(group)}

## {labels['main_notes']}

{section_list(long_notes, labels)}

## {labels['fragments']}

{section_list(short_notes, labels)}

## {labels['related_indexes']}

{related}
"""
        write_text_if_changed(root, theme["file"], content, apply, changed)

    aggregate_files: dict[str, list[Note]] = {}
    for theme in config["themes"]:
        aggregate_files.setdefault(theme["aggregate"], [])
    for note in notes:
        if note.short:
            aggregate_files[theme_by_id[note.primary]["aggregate"]].append(note)

    for aggregate, group in aggregate_files.items():
        group.sort(key=lambda note: note.rel)
        owner_themes = [theme for theme in config["themes"] if theme["aggregate"] == aggregate]
        theme_links = "\n".join(f"- {wiki_link(theme['file'], theme['title'])}" for theme in owner_themes) or f"- {labels['none']}"
        if group:
            body = "\n".join(
                f"""### {wiki_link(note.rel)}

{note.snippet_text}

- {labels['index']}: {wiki_link(theme_by_id[note.primary]['file'], theme_by_id[note.primary]['title'])}
"""
                for note in group
            )
        else:
            body = f"{labels['none']}\n"
        content = f"""# {base_title(aggregate)}

> {labels['short_collection_quote']}

- {labels['home']}: {wiki_link(config['home'], labels['home'])}
- {labels['fragments']}: {len(group)}

## {labels['indexes']}

{theme_links}

## {labels['collected_fragments']}

{body}
"""
        write_text_if_changed(root, aggregate, content, apply, changed)

    aggregate_links = "\n".join(f"- {wiki_link(file, base_title(file))}" for file in aggregate_files)
    write_text_if_changed(
        root,
        labels["fragment_overview_file"],
        f"""# {labels['fragment_overview']}

> {labels['fragment_overview_quote']}

- {labels['home']}: {wiki_link(config['home'], labels['home'])}
- {labels['fragment_notes']}: {sum(1 for note in notes if note.short)}

## {labels['collections']}

{aggregate_links}

## {labels['promotion_rule']}

- {labels['promotion_expand']}
- {labels['promotion_keep']}
- {labels['promotion_sensitive']}
""",
        apply,
        changed,
    )

    theme_links = "\n".join(f"- {wiki_link(theme['file'], theme['title'])}: {theme['description']}" for theme in config["themes"])
    write_text_if_changed(
        root,
        config["home"],
        f"""# {labels['home_title']}

> {labels['home_quote']}

{labels['home_body']}

## {labels['content_map']}

{theme_links}

## {labels['fragment_collections']}

- {wiki_link(labels['fragment_overview_file'], labels['fragment_overview'])}
{aggregate_links}

## {labels['organization_rules']}

- {labels['rule_new']}
- {labels['rule_short']}
- {labels['rule_mature']}
- {labels['rule_sensitive']}

## {labels['coverage']}

- {labels['source_markdown_files']}: {len(notes)}
- {labels['topic_indexes']}: {len(config['themes'])}
- {labels['short_fragments']}: {sum(1 for note in notes if note.short)}
""",
        apply,
        changed,
    )


def main() -> int:
    args = parse_args()
    command = {"rebuild": "index", "reorganize": "reorg", "setup": "schedule"}.get(args.command, args.command)
    if not args.root:
        print("Missing vault root.", file=sys.stderr)
        return 2
    root = Path(args.root).resolve()
    if command == "schedule":
        print(json.dumps({
            "mode": "schedule",
            "root": str(root),
            "requiresScheduler": True,
            "action": "Use $note-mentat-schedule to set up, inspect, stop, or cancel scheduled indexing. For creation, ask the user to confirm schedule, cadence, and timezone before creating anything.",
            "recommendedPrompt": f"Use $note-mentat-schedule to set up scheduled indexing for {root}. Scheduled runs should use $note-mentat-index, apply changes, validate generated wiki links, and report the summary.",
        }, ensure_ascii=False, indent=2))
        return 0

    if command == "reorg" and args.apply:
        git_state = reorg_git_state(root)
        if not git_state["clean"] and not args.confirm_reorg_risk:
            print(json.dumps({
                "error": "reorg_requires_confirmation",
                "root": str(root),
                "git": git_state,
                "action": "Commit or back up the vault, or get explicit user acceptance, then rerun with --confirm-reorg-risk.",
            }, ensure_ascii=False, indent=2), file=sys.stderr)
            return 3

    language = detect_language(root) if args.language == "auto" else args.language
    labels = LABELS[language]
    config = load_config(root, args.config, language)
    cfg_hash = config_hash(config, args.max_chars, language)
    cache = {"version": CACHE_VERSION, "notes": {}} if args.no_cache else load_cache(root)
    cached_notes = cache.get("notes", {})
    theme_by_id = {theme["id"]: theme for theme in config["themes"]}
    source_files = [
        path
        for path in walk_md(root, EXCLUDE_SOURCE_DIRS)
        if str(path.relative_to(root)).replace(os.sep, "/") != config["home"]
    ]

    notes: list[Note] = []
    analyzed = 0
    reused = 0
    for absolute in source_files:
        rel = str(absolute.relative_to(root)).replace(os.sep, "/")
        stat = absolute.stat()
        entry = cached_notes.get(rel)
        if not args.no_cache and cache_entry_valid(entry, stat, cfg_hash):
            notes.append(note_from_cache(rel, absolute, stat, entry))
            reused += 1
        else:
            notes.append(analyze_note(absolute, rel, config["themes"], args.max_chars, labels))
            analyzed += 1

    move_map: dict[str, str] = {note.rel: note.rel for note in notes}
    moved_files: list[dict[str, str]] = []
    if command == "reorg":
        move_map = plan_moves(notes, theme_by_id, args.move_root)
        for note in notes:
            destination = move_map[note.original_rel]
            if note.text is None:
                note.text = strip_generated_block(read_text(note.original_absolute))
            note.text = rewrite_moved_links(note.text, move_map)
            note.rel = destination
            note.absolute = root / destination
            if note.original_rel != note.rel:
                moved_files.append({"from": note.original_rel, "to": note.rel})

    nearby = build_nearby(notes)
    changed_files: list[str] = []
    build_outputs(root, notes, config, theme_by_id, labels, args.apply, changed_files)

    next_cache_notes: dict[str, Any] = {}
    for note in notes:
        related_block = build_related_block(note, theme_by_id, config, labels, nearby)
        should_write_source = note.cached_related_block != related_block or note.text is not None or note.original_absolute != note.absolute
        if should_write_source:
            if note.text is None:
                note.text = strip_generated_block(read_text(note.original_absolute))
            sep = "" if not note.text else "\n" if note.text.endswith("\n") else "\n\n"
            next_text = f"{note.text}{sep}{related_block}".rstrip("\n") + "\n"
            previous = read_text(note.absolute) if note.absolute.exists() else None
            if previous != next_text:
                changed_files.append(note.rel)
                if args.apply:
                    note.absolute.parent.mkdir(parents=True, exist_ok=True)
                    note.absolute.write_text(next_text, encoding="utf-8")
            if args.apply and note.original_absolute != note.absolute and note.original_absolute.exists():
                note.original_absolute.unlink()
        note.mtime_ns = note.absolute.stat().st_mtime_ns if args.apply and note.absolute.exists() else note.mtime_ns
        note.size = note.absolute.stat().st_size if args.apply and note.absolute.exists() else note.size
        next_cache_notes[note.rel] = note_to_cache_entry(note, cfg_hash, related_block)

    next_cache = {
        "version": CACHE_VERSION,
        "root": str(root),
        "config_hash": cfg_hash,
        "max_chars": args.max_chars,
        "language": language,
        "updated_at": int(time.time()),
        "notes": next_cache_notes,
    }
    save_cache(root, next_cache, args.apply and not args.no_cache)

    generated_links, no_wiki, broken_links = generated_link_stats(root, config, labels)
    summary = {
        "mode": "apply" if args.apply else "dry-run",
        "command": command,
        "root": str(root),
        "sourceMarkdownFiles": len(notes),
        "topicIndexes": len(config["themes"]),
        "shortFragments": sum(1 for note in notes if note.short),
        "language": language,
        "cache": {
            "enabled": not args.no_cache,
            "reusedNotes": reused,
            "analyzedNotes": analyzed,
            "maxChars": args.max_chars,
        },
        "changedFiles": sorted(set(changed_files)),
        "changedFileCount": len(set(changed_files)),
        "movedFiles": moved_files,
        "movedFileCount": len(moved_files),
        "generatedLinks": generated_links,
        "markdownWithNoWikiLinks": no_wiki,
        "brokenGeneratedLinks": broken_links,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

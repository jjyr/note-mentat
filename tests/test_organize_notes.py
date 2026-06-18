import argparse
import contextlib
import importlib.util
import io
import json
import sys
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "organize_notes.py"
SPEC = importlib.util.spec_from_file_location("organize_notes", SCRIPT)
organize_notes = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
sys.modules[SPEC.name] = organize_notes
SPEC.loader.exec_module(organize_notes)


def args(**overrides):
    values = {
        "output": None,
        "plan_file": None,
        "apply": False,
        "no_commit": False,
        "commit_message": "note-mentat reindex",
        "move_root": ".",
        "max_chars": 0,
        "taxonomy_review": False,
        "no_cache": False,
    }
    values.update(overrides)
    return argparse.Namespace(**values)


def write_json(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def init_git(root: Path):
    subprocess.run(["git", "-C", str(root), "init"], check=True, capture_output=True, text=True)
    subprocess.run(["git", "-C", str(root), "config", "user.name", "Note Mentat Tests"], check=True)
    subprocess.run(["git", "-C", str(root), "config", "user.email", "tests@example.com"], check=True)


def commit_all(root: Path, message="initial"):
    subprocess.run(["git", "-C", str(root), "add", "-A", "--", "."], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-m", message], check=True, capture_output=True, text=True)


def file_stat(root: Path, rel: str):
    path = root / rel
    raw = path.read_bytes()
    text = organize_notes.strip_generated_blocks(raw.decode("utf-8", errors="replace"))
    stat = path.stat()
    return {
        "mtime_ns": stat.st_mtime_ns,
        "size": stat.st_size,
        "sha256": organize_notes.sha256_bytes(raw),
        "chars": len(text),
        "nonempty": sum(1 for line in text.splitlines() if line.strip()),
    }


def finance_taxonomy():
    return {
        "categories": [
            {
                "id": "finance",
                "title": "金融",
                "description": "金融笔记。",
                "index_path": "Indexes/金融.md",
                "destination_dir": "金融",
                "related_category_ids": [],
                "include_rules": ["金融"],
                "exclude_rules": [],
            }
        ],
        "collections": [
            {
                "id": "finance_fragments",
                "title": "金融碎片",
                "path": "Collections/金融碎片.md",
                "description": "金融短笔记。",
                "category_ids": ["finance"],
            }
        ],
    }


def write_state(root: Path, files=None, assignments=None, summaries=None, version=None):
    write_json(
        root / ".note-mentat" / "state.json",
        {
            "version": organize_notes.STATE_VERSION if version is None else version,
            "root": str(root),
            "updatedAt": "2026-06-18T00:00:00Z",
            "maxChars": 0,
            "planHash": "test",
            "home": {"path": "Home.md", "title": "Home", "body": "Test"},
            "labels": organize_notes.CHINESE_LABELS,
            "taxonomy": finance_taxonomy(),
            "assignments": assignments or {},
            "llm_summaries": summaries or {},
            "merged_fragments": [],
            "files": files or {},
        },
    )


class OrganizeNotesTests(unittest.TestCase):
    def setUp(self):
        self._original_summarize = organize_notes.summarize_with_deepseek

    def tearDown(self):
        organize_notes.summarize_with_deepseek = self._original_summarize

    def run_llm_plan(self, root: Path, output=".note-mentat/plan.json"):
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            organize_notes.command_llm_plan(args(output=output), root)
        return json.loads(stdout.getvalue())

    def test_no_changes_skips_llm_and_plan_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_git(root)
            (root / "金融").mkdir()
            (root / "金融" / "a.md").write_text("长期投资。\n", encoding="utf-8")
            commit_all(root)
            write_state(root, files={"金融/a.md": file_stat(root, "金融/a.md")})
            calls = []
            organize_notes.summarize_with_deepseek = lambda *a, **k: calls.append(a)

            summary = self.run_llm_plan(root)

            self.assertEqual(summary["mode"], "no-op")
            self.assertEqual(calls, [])
            self.assertFalse((root / ".note-mentat" / "plan.json").exists())

    def test_changed_file_only_calls_llm_for_changed_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_git(root)
            (root / "金融").mkdir()
            (root / "金融" / "changed.md").write_text("旧内容，包含足够多的上下文，避免被判定为碎片。\n" * 20, encoding="utf-8")
            (root / "金融" / "same.md").write_text("不变内容。\n", encoding="utf-8")
            commit_all(root)
            write_state(
                root,
                files={
                    "金融/changed.md": file_stat(root, "金融/changed.md"),
                    "金融/same.md": file_stat(root, "金融/same.md"),
                },
            )
            (root / "金融" / "changed.md").write_text("新投资想法，包含足够多的上下文，避免被判定为碎片。\n" * 20, encoding="utf-8")
            calls = []

            def fake(path, note_input, input_kind, *_):
                calls.append((path, input_kind, note_input))
                return {
                    "summary": "这是一个投资想法。",
                    "keywords": ["投资"],
                    "suggested_category": {"id": "finance", "title": "金融", "description": "金融笔记。", "is_existing": True},
                }

            organize_notes.summarize_with_deepseek = fake
            summary = self.run_llm_plan(root)
            plan = json.loads((root / ".note-mentat" / "plan.json").read_text(encoding="utf-8"))

            self.assertEqual(calls[0][0], "金融/changed.md")
            self.assertEqual(calls[0][1], "git_diff")
            self.assertIn("+新投资想法", calls[0][2])
            self.assertEqual(summary["llmCalls"], 1)
            self.assertEqual(list(plan["files"]), ["金融/changed.md"])

    def test_changed_note_preserves_existing_related_and_secondary_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_git(root)
            (root / "金融").mkdir()
            (root / "想法").mkdir()
            (root / "工作").mkdir()
            (root / "金融" / "changed.md").write_text("旧内容，包含足够多的上下文，避免被判定为碎片。\n" * 20, encoding="utf-8")
            (root / "想法" / "related.md").write_text("相关内容。\n", encoding="utf-8")
            (root / "工作" / "secondary.md").write_text("工作内容。\n", encoding="utf-8")
            commit_all(root)
            write_state(
                root,
                files={"金融/changed.md": file_stat(root, "金融/changed.md")},
                assignments={
                    "金融/changed.md": {
                        "category_id": "finance",
                        "secondary_category_ids": ["work"],
                        "related_paths": ["想法/related.md"],
                        "is_fragment": False,
                        "collection_id": None,
                        "snippet": "旧摘要。",
                        "destination_name": "changed.md",
                        "move": False,
                    }
                },
            )
            (root / "金融" / "changed.md").write_text("新投资想法，包含足够多的上下文，避免被判定为碎片。\n" * 20, encoding="utf-8")

            def fake(*_):
                return {
                    "summary": "这是新投资摘要。",
                    "keywords": ["投资"],
                    "suggested_category": {"id": "finance", "title": "金融", "description": "金融笔记。", "is_existing": True},
                }

            organize_notes.summarize_with_deepseek = fake
            self.run_llm_plan(root)
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                organize_notes.command_index(args(plan_file=".note-mentat/plan.json", apply=True, no_commit=True), root)
            state = json.loads((root / ".note-mentat" / "state.json").read_text(encoding="utf-8"))
            assignment = state["assignments"]["金融/changed.md"]

            self.assertEqual(assignment["secondary_category_ids"], ["work"])
            self.assertEqual(assignment["related_paths"], ["想法/related.md"])
            self.assertEqual(assignment["snippet"], "这是新投资摘要。")

    def test_sha_cache_avoids_llm_call(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_git(root)
            (root / "金融").mkdir()
            (root / "金融" / "cached.md").write_text("旧内容。\n", encoding="utf-8")
            commit_all(root)
            (root / "金融" / "cached.md").write_text("缓存投资想法。\n", encoding="utf-8")
            sha = file_stat(root, "金融/cached.md")["sha256"]
            write_state(root, files={"金融/cached.md": {"sha256": "old"}}, summaries={
                sha: {
                    "summary": "缓存摘要。",
                    "keywords": ["缓存"],
                    "suggested_category": {"id": "finance", "title": "金融", "description": "金融笔记。", "is_existing": True},
                }
            })
            calls = []
            organize_notes.summarize_with_deepseek = lambda *a, **k: calls.append(a)

            summary = self.run_llm_plan(root)
            plan = json.loads((root / ".note-mentat" / "plan.json").read_text(encoding="utf-8"))

            self.assertEqual(calls, [])
            self.assertEqual(summary["llmCalls"], 0)
            self.assertEqual(plan["files"]["金融/cached.md"]["snippet"], "缓存摘要。")

    def test_old_v2_state_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_git(root)
            (root / "金融").mkdir()
            (root / "金融" / "a.md").write_text("已有文件。\n", encoding="utf-8")
            commit_all(root)
            write_state(root, files={"金融/a.md": file_stat(root, "金融/a.md")}, version=2)
            calls = []

            def fake(path, *_):
                calls.append(path)
                return {
                    "summary": "旧 state 被忽略后重新摘要。",
                    "keywords": ["重建"],
                    "suggested_category": {"id": "finance", "title": "金融", "description": "金融笔记。", "is_existing": True},
                }

            organize_notes.summarize_with_deepseek = fake
            summary = self.run_llm_plan(root)

            self.assertEqual(calls, ["金融/a.md"])
            self.assertEqual(summary["changedPaths"], ["金融/a.md"])

    def test_new_category_is_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_git(root)
            (root / "金融").mkdir()
            (root / "金融" / "ai.md").write_text("模型研究长文，不是金融。\n这是一段较长内容，避免碎片。\n" * 20, encoding="utf-8")
            commit_all(root)

            def fake(*_):
                return {
                    "summary": "这是一篇模型研究笔记。",
                    "keywords": ["模型"],
                    "suggested_category": {"id": "research", "title": "研究", "description": "研究笔记。", "is_existing": False},
                }

            organize_notes.summarize_with_deepseek = fake
            self.run_llm_plan(root)
            plan = json.loads((root / ".note-mentat" / "plan.json").read_text(encoding="utf-8"))

            self.assertIn("research", {item["id"] for item in plan["taxonomy"]["categories"]})
            self.assertEqual(plan["files"]["金融/ai.md"]["category_id"], "research")

    def test_reorg_deletes_fragment_and_records_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_git(root)
            (root / "金融").mkdir()
            (root / "金融" / "idea.md").write_text("短投资想法。\n", encoding="utf-8")
            commit_all(root)

            def fake(*_):
                return {
                    "summary": "这是一个短投资想法。",
                    "keywords": ["投资", "想法"],
                    "suggested_category": {"id": "finance", "title": "金融", "description": "金融笔记。", "is_existing": True},
                }

            organize_notes.summarize_with_deepseek = fake
            self.run_llm_plan(root)
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                organize_notes.command_reorg(
                    args(plan_file=".note-mentat/plan.json", apply=True, no_commit=True),
                    root,
                )
            summary = json.loads(stdout.getvalue())
            state = json.loads((root / ".note-mentat" / "state.json").read_text(encoding="utf-8"))
            collection = (root / "Collections" / "金融碎片.md").read_text(encoding="utf-8")

            self.assertFalse((root / "金融" / "idea.md").exists())
            self.assertEqual(summary["deletedFragmentCount"], 1)
            self.assertEqual(len(state["merged_fragments"]), 1)
            self.assertIn("短投资想法。", collection)
            self.assertEqual(summary["deletedFragments"], ["金融/idea.md"])

    def test_sensitive_fragment_is_not_merged(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_git(root)
            (root / "金融").mkdir()
            (root / "金融" / "secret.md").write_text("password: abc\n", encoding="utf-8")
            commit_all(root)

            def fake(*_):
                return {
                    "summary": "这是一条敏感记录。",
                    "keywords": ["敏感"],
                    "suggested_category": {"id": "finance", "title": "金融", "description": "金融笔记。", "is_existing": True},
                }

            organize_notes.summarize_with_deepseek = fake
            self.run_llm_plan(root)
            plan = json.loads((root / ".note-mentat" / "plan.json").read_text(encoding="utf-8"))

            self.assertEqual(plan["fragment_merge_actions"], [])

    def test_llm_failure_does_not_write_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_git(root)
            (root / "金融").mkdir()
            (root / "金融" / "a.md").write_text("新文件。\n", encoding="utf-8")
            commit_all(root)

            def fail(*_):
                raise organize_notes.PlanError("bad json")

            organize_notes.summarize_with_deepseek = fail
            with self.assertRaises(organize_notes.PlanError):
                self.run_llm_plan(root)
            self.assertFalse((root / ".note-mentat" / "plan.json").exists())

    def test_index_rejects_delete_fragment_actions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_git(root)
            (root / "金融").mkdir()
            (root / "金融" / "idea.md").write_text("短投资想法。\n", encoding="utf-8")
            commit_all(root)
            plan = {
                "plan_version": organize_notes.PLAN_VERSION,
                "scope": {
                    "changed_paths": ["金融/idea.md"],
                    "deleted_paths": [],
                    "affected_paths": [],
                    "full_rebuild": False,
                    "taxonomy_changed": True,
                },
                "labels": organize_notes.CHINESE_LABELS,
                "home": {"path": "Home.md", "title": "Home", "body": "Test"},
                "taxonomy": finance_taxonomy(),
                "files": {
                    "金融/idea.md": {
                        "category_id": "finance",
                        "secondary_category_ids": [],
                        "related_paths": [],
                        "is_fragment": True,
                        "collection_id": "finance_fragments",
                        "snippet": "短投资想法。",
                        "destination_name": "idea.md",
                        "move": False,
                    }
                },
                "fragment_merge_actions": [
                    {
                        "collection_id": "finance_fragments",
                        "target_path": "Collections/金融碎片.md",
                        "source_paths": ["金融/idea.md"],
                        "delete_sources": True,
                    }
                ],
            }
            write_json(root / ".note-mentat" / "plan.json", plan)

            with self.assertRaises(organize_notes.PlanError):
                organize_notes.command_index(args(plan_file=".note-mentat/plan.json"), root)


if __name__ == "__main__":
    unittest.main()

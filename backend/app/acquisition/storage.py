import json
import re
import time
from pathlib import Path

from app.acquisition.schemas import AcquisitionItem, RunRecord, StoragePolicy
from app.core.config import settings


SAFE_NAME = re.compile(r"[^a-zA-Z0-9_.-]+")


def safe_name(value: str) -> str:
    return SAFE_NAME.sub("_", value)[:120]


class StorageService:
    def __init__(self) -> None:
        self.root = settings.storage_root
        for folder in ("raw", "normalized", "outputs", "screenshots", "logs", "runs", "config"):
            (self.root / folder).mkdir(parents=True, exist_ok=True)
        self.policy_path = self.root / "config" / "storage_policy.json"

    def store_item(self, item: AcquisitionItem, save_raw: bool, save_html: bool, save_markdown: bool) -> AcquisitionItem:
        item_id = safe_name(item.item_id)
        if save_raw:
            raw_path = self.root / "raw" / f"{item_id}.json"
            raw_path.write_text(json.dumps(item.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")
            item.raw_file_path = str(raw_path)
        if save_html and item.html:
            html_path = self.root / "normalized" / f"{item_id}.html"
            html_path.write_text(item.html, encoding="utf-8")
            item.html_file_path = str(html_path)
        if save_markdown and item.markdown:
            markdown_path = self.root / "normalized" / f"{item_id}.md"
            markdown_path.write_text(item.markdown, encoding="utf-8")
            item.markdown_file_path = str(markdown_path)
        return item

    def save_run(self, run: RunRecord) -> None:
        path = self.root / "runs" / f"{safe_name(run.run_id)}.json"
        path.write_text(json.dumps(run.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")

    def list_runs(self) -> list[RunRecord]:
        runs = []
        for path in sorted((self.root / "runs").glob("*.json"), reverse=True):
            runs.append(RunRecord(**json.loads(path.read_text(encoding="utf-8"))))
        return runs

    def get_run(self, run_id: str) -> RunRecord:
        path = self.root / "runs" / f"{safe_name(run_id)}.json"
        if not path.exists():
            raise KeyError(run_id)
        return RunRecord(**json.loads(path.read_text(encoding="utf-8")))

    def list_outputs(self) -> list[dict]:
        outputs = []
        for path in sorted((self.root / "outputs").glob("*.json")):
            outputs.append(json.loads(path.read_text(encoding="utf-8")))
        return outputs

    def resolve_item_file(self, folder: str, item_id: str, suffix: str) -> Path:
        path = self.root / folder / f"{safe_name(item_id)}{suffix}"
        if not path.exists():
            raise KeyError(item_id)
        return path

    def get_policy(self) -> StoragePolicy:
        if not self.policy_path.exists():
            return self.save_policy(StoragePolicy())
        return StoragePolicy(**json.loads(self.policy_path.read_text(encoding="utf-8")))

    def save_policy(self, policy: StoragePolicy) -> StoragePolicy:
        self.policy_path.parent.mkdir(parents=True, exist_ok=True)
        self.policy_path.write_text(json.dumps(policy.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")
        return policy

    def cleanup(self) -> dict:
        policy = self.get_policy()
        if policy.keep_forever_manual or policy.retention == "keep_forever_manual":
            return {"deleted": 0, "policy": policy.model_dump(), "message": "Retention policy keeps artifacts forever."}
        retention_days = {"keep_1_day": 1, "keep_7_days": 7, "keep_30_days": 30, "delete_after_download": 0}.get(policy.retention, 7)
        cutoff = time.time() - retention_days * 24 * 60 * 60
        deleted = 0
        for folder in ("raw", "normalized", "outputs", "screenshots", "runs"):
            for path in (self.root / folder).glob("*"):
                if path.is_file() and path.stat().st_mtime < cutoff:
                    path.unlink()
                    deleted += 1
        return {"deleted": deleted, "policy": policy.model_dump(), "message": "Cleanup completed."}


storage_service = StorageService()

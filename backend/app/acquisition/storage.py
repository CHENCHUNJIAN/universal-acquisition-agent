import json
import re
import time
from pathlib import Path

from app.acquisition.schemas import AcquisitionItem, RunRecord, StoragePolicy
from app.core.config import migrate_legacy_config_file, settings


SAFE_NAME = re.compile(r"[^a-zA-Z0-9_.-]+")


def safe_name(value: str) -> str:
    return SAFE_NAME.sub("_", value)[:120]


class StorageService:
    def __init__(self) -> None:
        self.root = settings.storage_root.resolve()
        for folder in ("raw", "normalized", "outputs", "screenshots", "logs", "runs", "config"):
            (self.root / folder).mkdir(parents=True, exist_ok=True)
        self.policy_path = self.root / "config" / "storage_policy.json"
        migrate_legacy_config_file("storage_policy.json")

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

    def run_payload(self, run: RunRecord) -> dict:
        task_metadata = run.request.metadata if run.request else {}
        retrieved_values = sorted(item.retrieved_at for item in run.items if item.retrieved_at)
        return {
            **run.model_dump(),
            "task_id": task_metadata.get("task_id"),
            "intent": task_metadata.get("intent"),
            "target": task_metadata.get("target") or run.request.query,
            "task_created_at": task_metadata.get("task_created_at"),
            "task_updated_at": task_metadata.get("task_updated_at"),
            "retrieved_at_start": retrieved_values[0] if retrieved_values else None,
            "retrieved_at_end": retrieved_values[-1] if retrieved_values else None,
        }

    def list_outputs(self) -> list[dict]:
        outputs = []
        for path in sorted((self.root / "outputs").glob("*.record.json"), reverse=True):
            record = json.loads(path.read_text(encoding="utf-8"))
            outputs.append(self.enrich_output_record(record))
        return outputs

    def enrich_output_record(self, output: dict) -> dict:
        enriched = dict(output)
        run_id = output.get("run_id")
        run = None
        if run_id:
            try:
                run = self.get_run(str(run_id))
            except KeyError:
                run = None
        if not run:
            return {
                **enriched,
                "task_id": None,
                "intent": None,
                "target": None,
                "provider_id": None,
                "run_created_at": None,
                "task_created_at": None,
                "task_updated_at": None,
                "retrieved_at_start": None,
                "retrieved_at_end": None,
            }
        task_metadata = run.request.metadata if run.request else {}
        retrieved_values = sorted(item.retrieved_at for item in run.items if item.retrieved_at)
        return {
            **enriched,
            "task_id": task_metadata.get("task_id"),
            "intent": task_metadata.get("intent"),
            "target": task_metadata.get("target") or run.request.query,
            "provider_id": run.provider_id,
            "run_created_at": run.created_at,
            "task_created_at": task_metadata.get("task_created_at"),
            "task_updated_at": task_metadata.get("task_updated_at"),
            "retrieved_at_start": retrieved_values[0] if retrieved_values else None,
            "retrieved_at_end": retrieved_values[-1] if retrieved_values else None,
        }

    def resolve_item_file(self, folder: str, item_id: str, suffix: str) -> Path:
        path = self.root / folder / f"{safe_name(item_id)}{suffix}"
        if not path.exists():
            raise KeyError(item_id)
        return path

    def get_policy(self) -> StoragePolicy:
        if not self.policy_path.exists():
            return self.save_policy(StoragePolicy())
        return StoragePolicy(**json.loads(self.policy_path.read_text(encoding="utf-8")))

    def policy_payload(self) -> dict:
        return {
            **self.get_policy().model_dump(),
            "storage_root": str(self.root),
        }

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

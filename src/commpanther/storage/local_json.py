import json
from dataclasses import asdict, fields
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from commpanther.config import paths
from commpanther.models.analysis import AnalysisResult
from commpanther.models.email import RawEmail


class GmailStateStore:
    @staticmethod
    def load() -> dict[str, Any]:
        if not paths.gmail_state_path.exists():
            return {}
        data: dict[str, Any] = json.loads(
            paths.gmail_state_path.read_text(encoding="utf-8")
        )
        return data

    @staticmethod
    def save(history_id: str) -> None:
        paths.runtime_dir.mkdir(parents=True, exist_ok=True)
        data = {
            "history_id": history_id,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        paths.gmail_state_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )


class DocsStateStore:
    @property
    def path(self) -> Path:
        return paths.runtime_dir / "docs_state.json"

    def _load(self) -> dict[str, Any]:
        if not self.path.exists():
            return {}
        data: dict[str, Any] = json.loads(self.path.read_text(encoding="utf-8"))
        return data

    def get(self, category: str) -> Any:
        return self._load().get(category)

    def set(self, category: str, doc_id: str) -> None:
        paths.runtime_dir.mkdir(parents=True, exist_ok=True)
        data = self._load()
        data[category] = doc_id
        self.path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )


class ProcessedEmailStore:
    @staticmethod
    def _load() -> dict[str, Any]:
        if not paths.processed_emails_path.exists():
            return {}
        data: dict[str, Any] = json.loads(
            paths.processed_emails_path.read_text(encoding="utf-8")
        )
        return data

    @staticmethod
    def _save(data: dict[str, Any]) -> None:
        paths.runtime_dir.mkdir(parents=True, exist_ok=True)
        paths.processed_emails_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def is_processed(self, gmail_id: str) -> bool:
        return gmail_id in self._load()

    def save_email(self, email: RawEmail) -> None:
        data = self._load()
        data[email.gmail_id] = {
            **asdict(email),
            "saved_at": datetime.now(timezone.utc).isoformat(),
        }
        self._save(data)

    def get_email(self, gmail_id: str) -> RawEmail | None:
        record: dict[str, Any] | None = self._load().get(gmail_id)
        if record is None:
            return None
        field_names = [field.name for field in fields(RawEmail)]
        payload = {key: record[key] for key in field_names}
        return RawEmail(**payload)

    def get_record(self, gmail_id: str) -> dict[str, Any] | None:
        record: dict[str, Any] | None = self._load().get(gmail_id)
        if not isinstance(record, dict):
            return None
        return record

    def save_analysis(self, gmail_id: str, analysis: AnalysisResult) -> bool:
        data = self._load()
        if gmail_id not in data:
            return False
        data[gmail_id]["analysis"] = analysis.model_dump(mode="json")
        data[gmail_id]["analyzed_at"] = datetime.now(timezone.utc).isoformat()
        self._save(data)
        return True

    def get_analysis(self, gmail_id: str) -> AnalysisResult | None:
        record: dict[str, Any] | None = self._load().get(gmail_id)
        if record is None:
            return None
        raw_analysis = record.get("analysis")
        if raw_analysis is None:
            return None
        return AnalysisResult.model_validate(raw_analysis)

    def mark_docs_updated(self, gmail_id: str, doc_id: str) -> bool:
        data = self._load()
        if gmail_id not in data:
            return False
        data[gmail_id]["docs_updated"] = True
        data[gmail_id]["docs_id"] = doc_id
        self._save(data)
        return True

    def mark_calendar_done(self, gmail_id: str, event_id: str | None = None) -> bool:
        data = self._load()
        if gmail_id not in data:
            return False
        data[gmail_id]["calendar_done"] = True
        data[gmail_id]["calendar_event_id"] = event_id
        self._save(data)
        return True

    def pending_analysis_ids(self) -> list[str]:
        return [
            gid for gid, rec in self._load().items() if "analysis" not in rec
        ]

    def pending_pipeline_ids(self) -> list[str]:
        return [
            gid
            for gid, rec in self._load().items()
            if "analysis" in rec
            and not (rec.get("docs_updated") and rec.get("calendar_done"))
        ]

    def count(self) -> int:
        return len(self._load())

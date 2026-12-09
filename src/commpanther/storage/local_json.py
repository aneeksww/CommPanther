import json
from dataclasses import asdict
from datetime import datetime, timezone

from commpanther.config import paths
from commpanther.models.analysis import AnalysisResult
from commpanther.models.email import RawEmail


class GmailStateStore:
    def load(self):
        if not paths.gmail_state_path.exists():
            return {}
        return json.loads(paths.gmail_state_path.read_text(encoding="utf-8"))

    def save(self, history_id):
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
    def path(self):
        return paths.runtime_dir / "docs_state.json"

    def _load(self):
        if not self.path.exists():
            return {}
        return json.loads(self.path.read_text(encoding="utf-8"))

    def get(self, category):
        return self._load().get(category)

    def set(self, category, doc_id):
        paths.runtime_dir.mkdir(parents=True, exist_ok=True)
        data = self._load()
        data[category] = doc_id
        self.path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )


class ProcessedEmailStore:
    def _load(self):
        if not paths.processed_emails_path.exists():
            return {}
        return json.loads(paths.processed_emails_path.read_text(encoding="utf-8"))

    def _save(self, data):
        paths.runtime_dir.mkdir(parents=True, exist_ok=True)
        paths.processed_emails_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def is_processed(self, gmail_id):
        return gmail_id in self._load()

    def save_email(self, email: RawEmail):
        data = self._load()
        data[email.gmail_id] = {
            **asdict(email),
            "saved_at": datetime.now(timezone.utc).isoformat(),
        }
        self._save(data)

    def get_email(self, gmail_id):
        record = self._load().get(gmail_id)
        if not record:
            return None
        fields = {key: record[key] for key in RawEmail.__dataclass_fields__}
        return RawEmail(**fields)

    def get_record(self, gmail_id):
        return self._load().get(gmail_id)

    def save_analysis(self, gmail_id, analysis):
        data = self._load()
        if gmail_id not in data:
            return False
        data[gmail_id]["analysis"] = analysis.model_dump(mode="json")
        data[gmail_id]["analyzed_at"] = datetime.now(timezone.utc).isoformat()
        self._save(data)
        return True

    def get_analysis(self, gmail_id):
        record = self._load().get(gmail_id)
        if not record or "analysis" not in record:
            return None
        return AnalysisResult.model_validate(record["analysis"])

    def mark_docs_updated(self, gmail_id, doc_id):
        data = self._load()
        if gmail_id not in data:
            return False
        data[gmail_id]["docs_updated"] = True
        data[gmail_id]["docs_id"] = doc_id
        self._save(data)
        return True

    def mark_calendar_done(self, gmail_id, event_id=None):
        data = self._load()
        if gmail_id not in data:
            return False
        data[gmail_id]["calendar_done"] = True
        data[gmail_id]["calendar_event_id"] = event_id
        self._save(data)
        return True

    def pending_analysis_ids(self):
        return [
            gid for gid, rec in self._load().items() if "analysis" not in rec
        ]

    def pending_pipeline_ids(self):
        return [
            gid
            for gid, rec in self._load().items()
            if "analysis" in rec
            and not (rec.get("docs_updated") and rec.get("calendar_done"))
        ]

    def count(self):
        return len(self._load())
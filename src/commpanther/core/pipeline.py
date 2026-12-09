from datetime import datetime, timezone


def process_email(email, llm, email_store, docs_client, calendar_client, calendar_enabled, reminders_count):
    record = email_store.get_record(email.gmail_id) or {}

    analysis = email_store.get_analysis(email.gmail_id)
    if analysis is None:
        analysis = llm.analyze_email(email)
        email_store.save_analysis(email.gmail_id, analysis)

    if not record.get("docs_updated"):
        doc_id = docs_client.append_record(email, analysis)
        email_store.mark_docs_updated(email.gmail_id, doc_id)

    record = email_store.get_record(email.gmail_id) or {}
    if not record.get("calendar_done"):
        event_id = None
        if calendar_enabled and _should_create_event(analysis):
            event_id, _ = calendar_client.create_event(email, analysis, reminders_count)
        email_store.mark_calendar_done(email.gmail_id, event_id)

    return analysis.category


def _should_create_event(analysis):
    if analysis.deadline_status != "confirmed" or analysis.deadline is None:
        return False

    deadline = analysis.deadline
    if deadline.tzinfo is None:
        deadline = deadline.replace(tzinfo=timezone.utc)

    return deadline > datetime.now(timezone.utc)
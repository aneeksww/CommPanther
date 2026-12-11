from commpanther.errors import AppError


FALLBACK_QUERY = "in:inbox newer_than:7d"
FALLBACK_LIMIT = 50


def sync_new_emails(client, state_store, email_store, full=False):
    state = state_store.load()
    history_id = state.get("history_id")

    current_history_id = client.get_history_id()

    if history_id and not full:
        new_ids = client.list_new_message_ids(history_id)
        mode = "history"

        if new_ids is None:
            new_ids = client.list_message_ids(query=FALLBACK_QUERY, max_results=FALLBACK_LIMIT)
            mode = "full"
    else:
        new_ids = client.list_message_ids(query=FALLBACK_QUERY, max_results=FALLBACK_LIMIT)
        mode = "full"

    emails = []

    for message_id in new_ids:
        if email_store.is_processed(message_id):
            continue

        try:
            email = client.get_email(message_id)
        except AppError as exc:
            if exc.code == "GMAIL_MESSAGE_NOT_FOUND":
                continue
            raise

        email_store.save_email(email)
        emails.append(email)

    state_store.save(current_history_id)

    return mode, emails
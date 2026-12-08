
BEGIN;

-- исходные письма
CREATE TABLE IF NOT EXISTS emails (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    gmail_message_id VARCHAR UNIQUE NOT NULL,
    thread_id VARCHAR,
    sender_email VARCHAR NOT NULL,
    subject TEXT,
    body TEXT,
    received_at TIMESTAMPTZ,
    original_url TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);


-- тематические группы
CREATE TABLE IF NOT EXISTS topics (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name VARCHAR NOT NULL,
    description TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);


-- попытки обработки писем
CREATE TABLE IF NOT EXISTS processing_runs (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email_id BIGINT NOT NULL REFERENCES emails(id),
    status VARCHAR NOT NULL DEFAULT 'running',
    started_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    finished_at TIMESTAMPTZ,
    error_message TEXT,

    CONSTRAINT chk_processing_runs_status
        CHECK (status IN ('running', 'success', 'error'))
);


-- результаты анализа
CREATE TABLE IF NOT EXISTS analyses (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email_id BIGINT NOT NULL REFERENCES emails(id),
    processing_run_id BIGINT NOT NULL UNIQUE
        REFERENCES processing_runs(id),
    topic_id BIGINT NOT NULL REFERENCES topics(id),
    category VARCHAR NOT NULL,
    summary TEXT,
    details JSONB,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_analyses_category
        CHECK (category IN ('urgent', 'important', 'later', 'no_action'))
);


-- постоянные идентификаторы задач
CREATE TABLE IF NOT EXISTS actions (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email_id BIGINT NOT NULL REFERENCES emails(id),
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);


-- версии задач
CREATE TABLE IF NOT EXISTS action_versions (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    action_id BIGINT NOT NULL REFERENCES actions(id),
    analysis_id BIGINT NOT NULL REFERENCES analyses(id),
    description TEXT NOT NULL,
    priority VARCHAR NOT NULL,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_action_analysis
        UNIQUE (action_id, analysis_id),

    CONSTRAINT chk_action_priority
        CHECK (priority IN ('high', 'medium', 'low'))
);


-- сроки выполнения задач
CREATE TABLE IF NOT EXISTS deadlines (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    action_version_id BIGINT NOT NULL
        REFERENCES action_versions(id),
    certainty VARCHAR NOT NULL,
    due_at TIMESTAMPTZ,
    original_text TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_deadline_certainty
        CHECK (certainty IN ('confirmed', 'ambiguous')),

    CONSTRAINT chk_confirmed_deadline
        CHECK (certainty <> 'confirmed' OR due_at IS NOT NULL)
);


-- документы по темам
CREATE TABLE IF NOT EXISTS google_docs (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    topic_id BIGINT NOT NULL UNIQUE REFERENCES topics(id),
    google_doc_id TEXT NOT NULL UNIQUE,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);


-- актуальные записи в документах
CREATE TABLE IF NOT EXISTS document_entries (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email_id BIGINT NOT NULL UNIQUE REFERENCES emails(id),
    analysis_id BIGINT NOT NULL REFERENCES analyses(id),
    google_doc_id BIGINT NOT NULL REFERENCES google_docs(id),
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);


-- операции синхронизации
CREATE TABLE IF NOT EXISTS document_sync_operations (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    document_entry_id BIGINT NOT NULL
        REFERENCES document_entries(id),
    target_google_doc_id BIGINT NOT NULL
        REFERENCES google_docs(id),
    operation_type VARCHAR NOT NULL,
    status VARCHAR NOT NULL DEFAULT 'pending',
    attempts INTEGER NOT NULL DEFAULT 0,
    error_message TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMPTZ,

    CONSTRAINT chk_document_operation_type
        CHECK (operation_type IN ('add', 'update', 'delete')),

    CONSTRAINT chk_document_operation_status
        CHECK (status IN ('pending', 'running', 'success', 'error')),

    CONSTRAINT chk_document_operation_attempts
        CHECK (attempts >= 0)
);


-- события в календаре
CREATE TABLE IF NOT EXISTS calendar_events (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    deadline_id BIGINT NOT NULL UNIQUE REFERENCES deadlines(id),
    google_event_id TEXT,
    calendar_id TEXT NOT NULL,
    event_status VARCHAR NOT NULL DEFAULT 'active',
    sync_status VARCHAR NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_calendar_google_event
        UNIQUE (calendar_id, google_event_id),

    CONSTRAINT chk_calendar_event_status
        CHECK (event_status IN ('active', 'outdated')),

    CONSTRAINT chk_calendar_sync_status
        CHECK (sync_status IN ('pending', 'synced', 'error')),

    CONSTRAINT chk_synced_event_has_id
        CHECK (sync_status <> 'synced' OR google_event_id IS NOT NULL)
);


-- частый поиск попыток обработки по письму и времени
CREATE INDEX IF NOT EXISTS idx_processing_runs_email
ON processing_runs(email_id, started_at DESC);

-- история анализов конкретного письма
CREATE INDEX IF NOT EXISTS idx_analyses_email
ON analyses(email_id, created_at DESC);

-- поиск анализов по теме
CREATE INDEX IF NOT EXISTS idx_analyses_topic
ON analyses(topic_id);

-- поиск задач конкретного письма
CREATE INDEX IF NOT EXISTS idx_actions_email
ON actions(email_id);

-- история версий задачи
CREATE INDEX IF NOT EXISTS idx_action_versions_action
ON action_versions(action_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_action_versions_analysis
ON action_versions(analysis_id);

-- поиск сроков задачи
CREATE INDEX IF NOT EXISTS idx_deadlines_action_version
ON deadlines(action_version_id);

-- поиск записей в конкретном Google Docs
CREATE INDEX IF NOT EXISTS idx_document_entries_doc
ON document_entries(google_doc_id);

-- поиск операций синхронизации, ожидающих обработки
CREATE INDEX IF NOT EXISTS idx_document_sync_status
ON document_sync_operations(status, created_at);

-- поиск событий календаря по статусу
CREATE INDEX IF NOT EXISTS idx_calendar_events_status
ON calendar_events(event_status, sync_status);


CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;


DROP TRIGGER IF EXISTS emails_updated_at ON emails;
DROP TRIGGER IF EXISTS topics_updated_at ON topics;
DROP TRIGGER IF EXISTS google_docs_updated_at ON google_docs;
DROP TRIGGER IF EXISTS document_entries_updated_at ON document_entries;
DROP TRIGGER IF EXISTS calendar_events_updated_at ON calendar_events;


-- EMAILS
CREATE TRIGGER emails_updated_at
BEFORE UPDATE ON emails
FOR EACH ROW
EXECUTE FUNCTION update_updated_at();


-- TOPICS
CREATE TRIGGER topics_updated_at
BEFORE UPDATE ON topics
FOR EACH ROW
EXECUTE FUNCTION update_updated_at();


-- GOOGLE_DOCS
CREATE TRIGGER google_docs_updated_at
BEFORE UPDATE ON google_docs
FOR EACH ROW
EXECUTE FUNCTION update_updated_at();


-- DOCUMENT_ENTRIES
CREATE TRIGGER document_entries_updated_at
BEFORE UPDATE ON document_entries
FOR EACH ROW
EXECUTE FUNCTION update_updated_at();


-- CALENDAR_EVENTS
CREATE TRIGGER calendar_events_updated_at
BEFORE UPDATE ON calendar_events
FOR EACH ROW
EXECUTE FUNCTION update_updated_at();


COMMIT;

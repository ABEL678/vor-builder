"""DDL-схема базы данных SQLite."""

DDL = """
-- Спецификации
CREATE TABLE IF NOT EXISTS specifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    spec_code TEXT NOT NULL,
    revision TEXT NOT NULL,
    revision_date DATE NOT NULL,
    discipline TEXT NOT NULL,
    source_file TEXT,
    source_hash TEXT,
    parsed_data JSON,
    status TEXT DEFAULT 'draft',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(spec_code, revision)
);

-- ВОР
CREATE TABLE IF NOT EXISTS vor_documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    spec_id INTEGER NOT NULL,
    vor_code TEXT,
    revision TEXT,
    revision_date DATE,
    output_file TEXT,
    generator_version TEXT,
    metrics JSON,
    status TEXT DEFAULT 'draft',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (spec_id) REFERENCES specifications(id)
);

-- Прослеживаемость
CREATE TABLE IF NOT EXISTS vor_traceability (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    vor_id INTEGER NOT NULL,
    vor_row INTEGER NOT NULL,
    spec_row_id INTEGER NOT NULL,
    FOREIGN KEY (vor_id) REFERENCES vor_documents(id)
);

-- Замечания
CREATE TABLE IF NOT EXISTS vor_feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    vor_id INTEGER NOT NULL,
    issue_text TEXT NOT NULL,
    severity TEXT,
    affected_rows JSON,
    fix_description TEXT,
    status TEXT DEFAULT 'open',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    fixed_at TIMESTAMP,
    FOREIGN KEY (vor_id) REFERENCES vor_documents(id)
);

-- Справочники (кэш YAML)
CREATE TABLE IF NOT EXISTS references_ (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ref_type TEXT NOT NULL,
    discipline TEXT,
    key TEXT NOT NULL,
    value TEXT NOT NULL,
    aliases JSON,
    priority INTEGER DEFAULT 0
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_refs_unique
    ON references_(ref_type, COALESCE(discipline, ''), key);

-- Кэш LLM
CREATE TABLE IF NOT EXISTS llm_cache (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    input_hash TEXT UNIQUE NOT NULL,
    input_text TEXT,
    output_text TEXT,
    model TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Индексы
CREATE INDEX IF NOT EXISTS idx_specs_code
    ON specifications(spec_code);
CREATE INDEX IF NOT EXISTS idx_specs_discipline
    ON specifications(discipline);
CREATE INDEX IF NOT EXISTS idx_vor_spec
    ON vor_documents(spec_id);
CREATE INDEX IF NOT EXISTS idx_trace_vor
    ON vor_traceability(vor_id);
CREATE INDEX IF NOT EXISTS idx_trace_spec
    ON vor_traceability(spec_row_id);
CREATE INDEX IF NOT EXISTS idx_feedback_vor
    ON vor_feedback(vor_id);
CREATE INDEX IF NOT EXISTS idx_feedback_status
    ON vor_feedback(status);
CREATE INDEX IF NOT EXISTS idx_refs_type
    ON references_(ref_type, discipline);
CREATE INDEX IF NOT EXISTS idx_llm_hash
    ON llm_cache(input_hash);

-- Позиции СО (сырые строки спецификации)
CREATE TABLE IF NOT EXISTS spec_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    spec_id INTEGER NOT NULL REFERENCES specifications(id)
        ON DELETE CASCADE,
    idx INTEGER NOT NULL,
    row_id INTEGER,
    section TEXT,
    code TEXT,
    type_mark TEXT,
    name TEXT,
    unit TEXT,
    quantity REAL,
    note TEXT,
    block TEXT,
    material TEXT,
    diameter INTEGER,
    category TEXT
);
CREATE INDEX IF NOT EXISTS idx_spec_items_spec_id
    ON spec_items(spec_id);

-- Позиции ВОР (сформированные WorkItem)
CREATE TABLE IF NOT EXISTS vor_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    vor_id INTEGER NOT NULL REFERENCES vor_documents(id)
        ON DELETE CASCADE,
    idx INTEGER NOT NULL,
    system TEXT,
    block TEXT,
    work_type TEXT,
    work_name TEXT,
    unit TEXT,
    quantity REAL,
    source_row_ids TEXT,
    type_mark TEXT,
    material TEXT,
    diameter INTEGER,
    is_pnr INTEGER DEFAULT 0,
    is_complex INTEGER DEFAULT 0,
    room TEXT
);
CREATE INDEX IF NOT EXISTS idx_vor_items_vor_id
    ON vor_items(vor_id);
"""

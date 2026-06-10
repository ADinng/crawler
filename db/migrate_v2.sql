-- Update status CHECK constraint to allow ai_processed
ALTER TABLE inbox_items DROP CONSTRAINT IF EXISTS inbox_items_status_check;
ALTER TABLE inbox_items ADD CONSTRAINT inbox_items_status_check
    CHECK (status IN ('pending', 'scraped', 'failed', 'ai_processed'));

-- Create processed_items table
CREATE TABLE IF NOT EXISTS processed_items (
    id                SERIAL PRIMARY KEY,
    inbox_item_id     INT NOT NULL REFERENCES inbox_items(id) ON DELETE CASCADE,
    summary           TEXT NOT NULL,
    key_insights      JSONB,
    tags              JSONB,
    career_score      INT NOT NULL CHECK (career_score BETWEEN 1 AND 5),
    life_fit_score    INT NOT NULL CHECK (life_fit_score BETWEEN 1 AND 5),
    curiosity_score   INT NOT NULL CHECK (curiosity_score BETWEEN 1 AND 5),
    total_score       INT GENERATED ALWAYS AS (career_score + life_fit_score + curiosity_score) STORED,
    routing           TEXT CHECK (routing IN ('thinking_vault', 'projects', 'medium', 'ignore')),
    vault_file_path   TEXT,
    llm_model         TEXT,
    llm_reasoning     TEXT,
    processed_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_processed_items_routing ON processed_items(routing);
CREATE INDEX IF NOT EXISTS idx_processed_items_inbox_item ON processed_items(inbox_item_id);
ALTER TABLE processed_items ADD CONSTRAINT processed_items_inbox_item_id_unique UNIQUE (inbox_item_id);

-- status is now one of: queued | running | done | needs_review | failed | cancelled | budget_exceeded
ALTER TABLE steps ADD COLUMN IF NOT EXISTS agent text NOT NULL DEFAULT 'coder';
ALTER TABLE projects
    ADD COLUMN IF NOT EXISTS tokens    int NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS revisions int NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS verdict   text;

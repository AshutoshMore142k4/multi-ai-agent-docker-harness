CREATE TABLE IF NOT EXISTS projects (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     text NOT NULL,
    prompt      text NOT NULL,
    status      text NOT NULL DEFAULT 'queued',
    answer      text,
    zip_key     text,
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS steps (
    id          bigserial PRIMARY KEY,
    project_id  uuid NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    n           int NOT NULL,
    tool        text NOT NULL,
    args        text NOT NULL,
    result      text NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS steps_project_idx ON steps (project_id, n);
CREATE INDEX IF NOT EXISTS projects_user_idx ON projects (user_id, created_at DESC);

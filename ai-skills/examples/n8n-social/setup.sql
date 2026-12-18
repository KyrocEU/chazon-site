CREATE SCHEMA IF NOT EXISTS chazon_lab;
CREATE TABLE IF NOT EXISTS chazon_lab.reel_queue (
 clip_id text NOT NULL, platform text NOT NULL, video text NOT NULL,
 cover text NOT NULL, caption text NOT NULL, title text NOT NULL,
 state text NOT NULL DEFAULT 'ready_for_review',
 added_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(clip_id,platform)
);

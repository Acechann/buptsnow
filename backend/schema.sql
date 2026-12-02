CREATE TABLE IF NOT EXISTS snowflakes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    submission_id TEXT NOT NULL UNIQUE CHECK(length(submission_id) = 36),
    shape INTEGER NOT NULL CHECK(typeof(shape) = 'integer' AND shape BETWEEN 0 AND 9),
    color INTEGER NOT NULL CHECK(typeof(color) = 'integer' AND color BETWEEN 0 AND 6),
    decoration INTEGER NOT NULL CHECK(typeof(decoration) = 'integer' AND decoration BETWEEN 0 AND 8),
    rotation INTEGER NOT NULL CHECK(typeof(rotation) = 'integer' AND rotation BETWEEN 0 AND 359),
    seed INTEGER NOT NULL CHECK(typeof(seed) = 'integer' AND seed BETWEEN 0 AND 4294967295),
    renderer_version INTEGER NOT NULL CHECK(typeof(renderer_version) = 'integer' AND renderer_version = 1),
    created_at TEXT NOT NULL,
    is_visible INTEGER NOT NULL DEFAULT 1 CHECK(is_visible IN (0, 1)),
    custom_rgb INTEGER CHECK(custom_rgb IS NULL OR
        (typeof(custom_rgb) = 'integer' AND custom_rgb BETWEEN 0 AND 16777215 AND color = 0))
);
CREATE INDEX IF NOT EXISTS visible_snowflakes ON snowflakes(id DESC) WHERE is_visible = 1;


-- Reference schema (the API also creates these tables automatically on startup).
CREATE TABLE IF NOT EXISTS documents (
    id          SERIAL PRIMARY KEY,
    title       VARCHAR(200) NOT NULL,
    body        TEXT NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS search_history (
    id            SERIAL PRIMARY KEY,
    query         VARCHAR(200) NOT NULL,
    result_count  INTEGER NOT NULL DEFAULT 0,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_search_history_query ON search_history (query);
CREATE INDEX IF NOT EXISTS ix_search_history_created_at ON search_history (created_at);

-- Top 5 searches per day: GROUP BY + RANK() window function (served by GET /popular)
SELECT day, query, cnt, rnk FROM (
    SELECT date(created_at) AS day, query, COUNT(*) AS cnt,
           RANK() OVER (PARTITION BY date(created_at) ORDER BY COUNT(*) DESC) AS rnk
    FROM search_history
    GROUP BY date(created_at), query
) ranked
WHERE rnk <= 5
ORDER BY day DESC, rnk;

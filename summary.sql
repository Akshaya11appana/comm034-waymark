WITH h AS (
  SELECT words AS w, SUM(occurrences) AS f FROM length GROUP BY words
), running AS (
  SELECT *, SUM(f) OVER (ORDER BY w) AS high, SUM(f) OVER () AS n FROM h
)
SELECT (SELECT count(*) FROM draft) AS drafts,
       COALESCE(SUM(f), 0) AS sentences,
       COALESCE(SUM(f*w), 0) AS tokens,
       ROUND(SUM(f*w)*1.0/SUM(f), 2) AS mean,
       AVG(CASE WHEN high >= (n+1)/2 AND high-f < (n+2)/2
                THEN w END) AS median,
       ROUND(100.0*SUM(CASE WHEN w>15 THEN f ELSE 0 END)/SUM(f), 1) AS long_pct
FROM running;

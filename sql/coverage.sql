-- Partition reporting-year rows without assuming why an ID is absent.
WITH tagged AS (
    SELECT a.year, a.gap,
           CASE WHEN b.employer_id IS NULL THEN 'only' ELSE 'matched' END AS cohort
    FROM reports AS a
    LEFT JOIN reports AS b
      ON a.employer_id = b.employer_id AND a.year <> b.year
), samples AS (
    SELECT year, gap, cohort FROM tagged
    UNION ALL
    SELECT year, gap, 'all' FROM tagged
), ranked AS (
    SELECT year, cohort, gap,
           ROW_NUMBER() OVER (PARTITION BY year, cohort ORDER BY gap) AS rn,
           COUNT(*) OVER (PARTITION BY year, cohort) AS n
    FROM samples
)
SELECT year, cohort, MAX(n) AS n,
       MIN(gap) + MAX(gap) AS median_twice
FROM ranked
WHERE rn IN ((n + 1) / 2, (n + 2) / 2)
GROUP BY year, cohort
ORDER BY year, cohort;

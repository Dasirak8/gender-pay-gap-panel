-- Each ID is one paired observation; group by baseline size, not final size.
WITH pairs AS (
    SELECT a.gap AS start_gap, b.gap AS end_gap, a.size AS start_size, b.size AS end_size
    FROM reports AS a
    JOIN reports AS b ON a.employer_id = b.employer_id
    WHERE a.year = :baseline AND b.year = :followup
), scopes AS (
    SELECT *, 'matched' AS bucket FROM pairs
    UNION ALL
    SELECT *, 'screened' FROM pairs
    WHERE start_size NOT IN ('Less than 250', 'Not Provided')
      AND end_size NOT IN ('Less than 250', 'Not Provided')
    UNION ALL
    SELECT *, 'band:' || start_size FROM pairs
), deltas AS (
    SELECT bucket, start_gap, end_gap,
           end_gap - start_gap AS signed_delta,
           ABS(end_gap) - ABS(start_gap) AS abs_delta
    FROM scopes
), ranked AS (
    SELECT *, COUNT(*) OVER (PARTITION BY bucket) AS n,
           ROW_NUMBER() OVER (PARTITION BY bucket ORDER BY signed_delta) AS rs,
           ROW_NUMBER() OVER (PARTITION BY bucket ORDER BY abs_delta) AS ra
    FROM deltas
), middle AS (
    SELECT *, CASE WHEN rs IN ((n + 1) / 2, (n + 2) / 2) THEN signed_delta END AS signed_mid,
              CASE WHEN ra IN ((n + 1) / 2, (n + 2) / 2) THEN abs_delta END AS abs_mid
    FROM ranked
)
SELECT bucket, COUNT(*) AS n,
       MIN(signed_mid) + MAX(signed_mid) AS signed_twice,
       MIN(abs_mid) + MAX(abs_mid) AS abs_twice,
       SUM(signed_delta < 0) AS lower_signed,
       SUM(signed_delta = 0) AS same_signed,
       SUM(signed_delta > 0) AS higher_signed,
       SUM(abs_delta < 0) AS closer_to_zero,
       SUM(abs_delta = 0) AS same_distance,
       SUM(abs_delta > 0) AS farther_from_zero,
       SUM(start_gap > 0) AS baseline_positive,
       SUM(start_gap > 0 AND end_gap <= 0) AS positive_to_nonpositive
FROM middle
GROUP BY bucket
ORDER BY bucket;

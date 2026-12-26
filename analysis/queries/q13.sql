-- Q13: What share of all ad spend comes from the top 10% of advertisers?
-- Definition: Top 10% of restaurants that ran Boost (spend_inr > 0), ranked by total ad spend.
WITH rest_spend AS (
    SELECT restaurant_id, SUM(spend_inr) AS spend_inr
    FROM main.fct_ad_delivery
    GROUP BY 1
    HAVING SUM(spend_inr) > 0
),
ranked AS (
    SELECT
        restaurant_id,
        spend_inr,
        ROW_NUMBER() OVER (ORDER BY spend_inr DESC, restaurant_id ASC) AS rn,
        COUNT(*) OVER () AS total_advertisers
    FROM rest_spend
)
SELECT
    ROUND(SUM(CASE WHEN rn <= CEIL(total_advertisers * 0.10) THEN spend_inr ELSE 0 END) * 100.0 / SUM(spend_inr), 4) AS top_10_pct_spend_share,
    CAST(CEIL(MAX(total_advertisers) * 0.10) AS INT) AS top_10_pct_advertiser_count,
    MAX(total_advertisers) AS total_advertisers
FROM ranked;

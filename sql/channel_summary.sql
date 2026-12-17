SELECT channel, SUM(impressions) AS impressions, SUM(clicks) AS clicks,
       SUM(leads) AS leads, SUM(conversions) AS conversions,
       SUM(spend_cents) AS spend_cents, SUM(revenue_cents) AS revenue_cents
FROM performance GROUP BY channel ORDER BY channel;

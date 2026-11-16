-- Top 3 reasons per deal per week (helps / hurts), for the Deal detail page.
select distinct on (snapshot_week, deal_id, rank) snapshot_week, deal_id, rank, feature, factor, direction, impact
from {{ source('ml', 'deal_score_factors') }}
order by snapshot_week, deal_id, rank, (source = 'production') desc

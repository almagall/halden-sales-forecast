select owner_id, team, quarter, quarter_start, quarter_end, quota_amount, won_amount, won_deals, attainment, is_complete
from {{ ref('fct_quota_attainment') }}

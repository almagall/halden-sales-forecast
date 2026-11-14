select
    owner_id,
    quarter,
    to_date(left(quarter, 4) || '-' || ((right(quarter, 1)::int - 1) * 3 + 1)::text || '-01', 'YYYY-MM-DD') as quarter_start,
    quota_amount::numeric(14, 2) as quota_amount,
    updated_at
from {{ source('raw_sheets', 'quotas') }}

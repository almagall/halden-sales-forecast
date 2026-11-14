select
    owner_id,
    week_of,
    quarter,
    commit_amount::numeric(14, 2)     as commit_amount,
    best_case_amount::numeric(14, 2)  as best_case_amount,
    updated_at
from {{ source('raw_sheets', 'rep_commits') }}

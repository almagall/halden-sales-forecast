select owner_id, rep_name, first_name, last_name, team, manager_name, first_quota_quarter
from {{ ref('dim_reps') }}

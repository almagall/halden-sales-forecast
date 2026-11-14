-- No snapshot may be labeled with an outcome that was already known when the snapshot was taken.
select deal_id, snapshot_week, outcome_known_at
from {{ ref('fct_deal_snapshots') }}
where outcome_known_at is not null
  and outcome_known_at < snapshot_week::timestamp at time zone 'UTC'

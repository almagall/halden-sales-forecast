select
    a.activity_id,
    a.activity_type,
    a.occurred_at,
    a.occurred_at::date as activity_date,
    a.logged_at,
    round(extract(epoch from a.logged_at - a.occurred_at) / 86400.0, 1) as days_to_log,
    a.owner_id,
    a.deal_id,
    a.contact_id,
    a.direction,
    a.outcome,
    a.subject,
    a.duration_minutes
from {{ ref('stg_hubspot__activities') }} a

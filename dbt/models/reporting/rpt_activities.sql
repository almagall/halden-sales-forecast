-- Logged activities for the Deal detail page.
select activity_id, deal_id, owner_id, activity_type, activity_date, occurred_at, direction, subject, duration_minutes
from {{ ref('fct_activities') }}
where deal_id is not null

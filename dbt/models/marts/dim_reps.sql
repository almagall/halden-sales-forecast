-- Sales reps (owners with quotas) and their team manager.
with owners as (select * from {{ ref('stg_hubspot__owners') }}),
quota_owners as (select owner_id, min(quarter_start) as first_quota_quarter from {{ ref('stg_sheets__quotas') }} group by 1),
managers as (
    select o.team, o.owner_name as manager_name
    from owners o left join quota_owners q using (owner_id)
    where q.owner_id is null
)
select
    o.owner_id,
    o.owner_name as rep_name,
    o.first_name,
    o.last_name,
    o.email,
    o.team,
    m.manager_name,
    q.first_quota_quarter,
    o.created_at as crm_user_since
from owners o
join quota_owners q using (owner_id)
left join managers m using (team)

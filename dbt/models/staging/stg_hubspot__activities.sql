-- All engagement types in one table. occurred_at = when it happened; logged_at = when it reached the CRM.
with emails as (
    select hs_object_id as activity_id, 'Email' as activity_type, hs_timestamp as occurred_at, hs_createdate as logged_at,
           hubspot_owner_id as owner_id, deal_id, contact_id,
           case hs_email_direction when 'INCOMING_EMAIL' then 'Inbound' else 'Outbound' end as direction,
           hs_email_status as outcome, hs_email_subject as subject, null::int as duration_minutes
    from {{ source('raw_hubspot', 'emails') }}
),
calls as (
    select hs_object_id, 'Call', hs_timestamp, hs_createdate, hubspot_owner_id, deal_id, contact_id,
           initcap(hs_call_direction), hs_call_disposition, hs_call_title, round(hs_call_duration / 60000.0)::int
    from {{ source('raw_hubspot', 'calls') }}
),
meetings as (
    select hs_object_id, 'Meeting', hs_timestamp, hs_createdate, hubspot_owner_id, deal_id, contact_id,
           null, initcap(hs_meeting_outcome), hs_meeting_title,
           (extract(epoch from hs_meeting_end_time - hs_meeting_start_time) / 60)::int
    from {{ source('raw_hubspot', 'meetings') }}
),
notes as (
    select hs_object_id, 'Note', hs_timestamp, hs_createdate, hubspot_owner_id, deal_id, contact_id,
           null, null, left(hs_note_body, 120), null::int
    from {{ source('raw_hubspot', 'notes') }}
),
tasks as (
    select hs_object_id, 'Task', hs_timestamp, hs_createdate, hubspot_owner_id, deal_id, contact_id,
           null, initcap(replace(hs_task_status, '_', ' ')), hs_task_subject, null::int
    from {{ source('raw_hubspot', 'tasks') }}
)
select * from emails
union all select * from calls
union all select * from meetings
union all select * from notes
union all select * from tasks

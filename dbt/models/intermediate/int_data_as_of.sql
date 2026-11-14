-- The "as of" date for the data: the last day any CRM record changed. Hygiene flags and
-- "days since" measures use this instead of today's date, so a paused dataset doesn't look stale.
select greatest(
    (select max(modified_at) from {{ ref('stg_hubspot__deals') }}),
    (select max(logged_at) from {{ ref('stg_hubspot__activities') }})
)::date as as_of_date

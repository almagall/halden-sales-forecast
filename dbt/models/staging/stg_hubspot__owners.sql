select
    id                          as owner_id,
    firstname                   as first_name,
    lastname                    as last_name,
    firstname || ' ' || lastname as owner_name,
    lower(email)                as email,
    teams                       as team,
    archived                    as is_archived,
    createdat                   as created_at
from {{ source('raw_hubspot', 'owners') }}

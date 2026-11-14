select
    hs_object_id            as contact_id,
    firstname               as first_name,
    lastname                as last_name,
    lower(email)            as email,
    jobtitle                as job_title,
    hs_buying_role          as buying_role,
    hs_buying_role = 'DECISION_MAKER' as is_decision_maker,
    associatedcompanyid     as company_id,
    createdate              as created_at,
    hs_lastmodifieddate     as modified_at
from {{ source('raw_hubspot', 'contacts') }}

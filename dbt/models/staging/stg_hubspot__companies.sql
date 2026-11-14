select
    hs_object_id            as company_id,
    trim(name)              as company_name,
    lower(nullif(trim(domain), '')) as domain,
    industry,
    numberofemployees       as employees,
    annualrevenue::numeric  as annual_revenue,
    city,
    state,
    createdate              as created_at,
    hubspot_owner_id        as owner_id,
    hs_lastmodifieddate     as modified_at
from {{ source('raw_hubspot', 'companies') }}

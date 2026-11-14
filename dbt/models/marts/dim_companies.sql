with companies as (select * from {{ ref('stg_hubspot__companies') }}),
normalized as (
    select
        *,
        trim(regexp_replace(regexp_replace(lower(company_name), '\s+(inc\.?|llc)$', ''), '\s+', ' ', 'g')) as name_key
    from companies
)
select
    n.company_id,
    n.company_name,
    n.domain,
    n.industry,
    n.employees,
    case
        when n.employees < 100 then 'SMB'
        when n.employees < 1000 then 'Mid-market'
        when n.employees >= 1000 then 'Enterprise'
    end as segment,
    n.annual_revenue,
    n.city,
    n.state,
    n.owner_id,
    n.created_at,
    -- a CRM hygiene flag: same domain or name as an older record
    exists (
        select 1 from normalized o
        where o.company_id <> n.company_id
          and o.created_at < n.created_at
          and (o.domain = n.domain or o.name_key = n.name_key)
    ) as is_probable_duplicate
from normalized n

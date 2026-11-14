-- Primary company per deal (HubSpot allows several; Halden's deals have one).
select deal_id, min(company_id) as company_id
from {{ ref('stg_hubspot__deal_companies') }}
group by deal_id

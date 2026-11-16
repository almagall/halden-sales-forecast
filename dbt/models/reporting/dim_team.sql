select distinct team from {{ ref('dim_reps') }} where team is not null

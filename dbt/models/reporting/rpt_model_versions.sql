select version, model_type, trained_at, train_cutoff, reason, holdout_brier, holdout_ece, holdout_auc_this_quarter,
    is_challenger, promoted, decision
from {{ source('ml', 'model_versions') }}

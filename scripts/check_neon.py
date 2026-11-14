"""Check 1: can we reach both Neon databases?"""

from _env import sqlalchemy_url
from sqlalchemy import create_engine, text

for var in ("HALDEN_DATABASE_URL", "MLFLOW_DATABASE_URL"):
    engine = create_engine(sqlalchemy_url(var))
    with engine.connect() as conn:
        db, version = conn.execute(text("select current_database(), version()")).one()
        schemas = (
            conn.execute(
                text(
                    "select schema_name from information_schema.schemata "
                    "where schema_name not like 'pg_%' and schema_name <> 'information_schema' order by 1"
                )
            )
            .scalars()
            .all()
        )
    print(f"OK  {var}: database={db}  schemas={schemas}")
    print(f"    {version.split(',')[0]}")

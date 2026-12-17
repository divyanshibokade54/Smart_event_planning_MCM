from sqlalchemy import inspect
from databse.connection import engine

inspector = inspect(engine)

for table in ["staff", "emergency_alerts"]:
    print(f"\n{table} columns:")
    for column in inspector.get_columns(table):
        print(column["name"])
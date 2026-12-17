
from sqlalchemy import inspect, text
from databse.connection import engine

inspector = inspect(engine)

if "emergency_alerts" not in inspector.get_table_names():
    print("emergency_alerts table does not exist.")
else:
    columns = [
        column["name"]
        for column in inspector.get_columns("emergency_alerts")
    ]

    with engine.begin() as connection:
        if "assigned_doctor_id" not in columns:
            connection.execute(text(
                "ALTER TABLE emergency_alerts "
                "ADD COLUMN assigned_doctor_id INTEGER"
            ))
            print("assigned_doctor_id added.")

        if "acknowledged_at" not in columns:
            connection.execute(text(
                "ALTER TABLE emergency_alerts "
                "ADD COLUMN acknowledged_at DATETIME"
            ))
            print("acknowledged_at added.")

    print("Migration completed.")

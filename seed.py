"""Seed script to populate the database with sample economic indicator data."""
from datetime import date
from decimal import Decimal

from app.database.connection import engine, SessionLocal, Base
from app.models.indicator import Indicator, IndicatorType

Base.metadata.create_all(bind=engine)

SEED_DATA = [
    # DOLAR
    ("DOLAR", "2025-01-02", Decimal("5.9234"), "BACEN"),
    ("DOLAR", "2025-01-03", Decimal("5.9512"), "BACEN"),
    ("DOLAR", "2025-01-06", Decimal("5.9876"), "BACEN"),
    ("DOLAR", "2025-01-07", Decimal("6.0123"), "BACEN"),
    ("DOLAR", "2025-01-08", Decimal("5.9745"), "BACEN"),
    ("DOLAR", "2025-02-03", Decimal("6.0432"), "BACEN"),
    ("DOLAR", "2025-02-04", Decimal("6.0891"), "BACEN"),
    ("DOLAR", "2025-02-05", Decimal("6.1234"), "BACEN"),
    ("DOLAR", "2025-02-06", Decimal("6.0756"), "BACEN"),
    ("DOLAR", "2025-02-07", Decimal("6.1102"), "BACEN"),
    ("DOLAR", "2025-03-03", Decimal("5.8912"), "BACEN"),
    ("DOLAR", "2025-03-04", Decimal("5.8567"), "BACEN"),
    ("DOLAR", "2025-03-05", Decimal("5.8234"), "BACEN"),
    ("DOLAR", "2025-03-06", Decimal("5.8701"), "BACEN"),
    ("DOLAR", "2025-03-07", Decimal("5.8456"), "BACEN"),
    # EURO
    ("EURO", "2025-01-02", Decimal("6.2345"), "BACEN"),
    ("EURO", "2025-01-03", Decimal("6.2678"), "BACEN"),
    ("EURO", "2025-01-06", Decimal("6.3012"), "BACEN"),
    ("EURO", "2025-01-07", Decimal("6.3456"), "BACEN"),
    ("EURO", "2025-01-08", Decimal("6.2890"), "BACEN"),
    ("EURO", "2025-02-03", Decimal("6.3567"), "BACEN"),
    ("EURO", "2025-02-04", Decimal("6.4012"), "BACEN"),
    ("EURO", "2025-02-05", Decimal("6.4345"), "BACEN"),
    ("EURO", "2025-02-06", Decimal("6.3789"), "BACEN"),
    ("EURO", "2025-02-07", Decimal("6.4123"), "BACEN"),
    ("EURO", "2025-03-03", Decimal("6.1890"), "BACEN"),
    ("EURO", "2025-03-04", Decimal("6.1567"), "BACEN"),
    ("EURO", "2025-03-05", Decimal("6.1234"), "BACEN"),
    ("EURO", "2025-03-06", Decimal("6.1701"), "BACEN"),
    ("EURO", "2025-03-07", Decimal("6.1456"), "BACEN"),
    # INCC
    ("INCC", "2025-01-31", Decimal("0.6200"), "FGV"),
    ("INCC", "2025-02-28", Decimal("0.5800"), "FGV"),
    ("INCC", "2025-03-31", Decimal("0.5100"), "FGV"),
    ("INCC", "2025-04-30", Decimal("0.4800"), "FGV"),
    ("INCC", "2025-05-30", Decimal("0.4500"), "FGV"),
    # IPA-DI
    ("IPA_DI", "2025-01-31", Decimal("0.7800"), "FGV"),
    ("IPA_DI", "2025-02-28", Decimal("0.7200"), "FGV"),
    ("IPA_DI", "2025-03-31", Decimal("0.6500"), "FGV"),
    ("IPA_DI", "2025-04-30", Decimal("0.6100"), "FGV"),
    ("IPA_DI", "2025-05-30", Decimal("0.5700"), "FGV"),
]


def seed():
    db = SessionLocal()
    try:
        count = db.query(Indicator).count()
        if count > 0:
            print(f"Database already has {count} records. Skipping seed.")
            return

        for indicator_type, ref_date, value, source in SEED_DATA:
            db.add(
                Indicator(
                    indicator_type=IndicatorType(indicator_type),
                    reference_date=date.fromisoformat(ref_date),
                    value=value,
                    source=source,
                )
            )
        db.commit()
        print(f"Seeded {len(SEED_DATA)} records successfully.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()

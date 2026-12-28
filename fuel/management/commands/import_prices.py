import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from fuel.models import FuelPrice

HEADER = ["OPIS Truckstop ID", "Truckstop Name", "Address", "City", "State", "Rack ID", "Retail Price"]
US_STATES = frozenset(
    "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO "
    "MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
)


class Command(BaseCommand):
    help = "Replace the local US price snapshot from the assessment CSV."

    def add_arguments(self, parser):
        parser.add_argument("path", nargs="?", type=Path,
                            default=settings.BASE_DIR / "fuel-prices-for-be-assessment.csv")

    def handle(self, *args, **options):
        prices = {}
        excluded = duplicates = 0
        try:
            with options["path"].open(encoding="utf-8-sig", newline="") as source:
                rows = csv.reader(source, strict=True)
                if next(rows, None) != HEADER:
                    raise CommandError("Unexpected CSV header.")
                for row in rows:
                    if len(row) != 7 or not all(field.strip() for field in row):
                        raise CommandError(f"Incomplete row at line {rows.line_num}.")
                    opis, name, address, city, state, rack, raw = map(str.strip, row)
                    if state not in US_STATES:
                        excluded += 1
                        continue
                    price = Decimal(raw)
                    if not price.is_finite() or not 0 < price < 10000 or price.as_tuple().exponent < -8:
                        raise CommandError(f"Invalid price at line {rows.line_num}.")
                    key = (int(opis), name, address, city, state, int(rack), price)
                    if key in prices:
                        duplicates += 1
                        continue
                    prices[key] = FuelPrice(
                        opis_id=int(opis), name=name, address=address, city=city,
                        state=state, rack_id=int(rack), retail_price=price,
                    )
        except (OSError, UnicodeError, csv.Error) as exc:
            raise CommandError(str(exc)) from exc
        except (InvalidOperation, ValueError) as exc:
            raise CommandError(f"Invalid number at line {rows.line_num}.") from exc

        if not prices:
            raise CommandError("No US prices found.")
        with transaction.atomic():
            FuelPrice.objects.all().delete()
            FuelPrice.objects.bulk_create(prices.values())
        self.stdout.write(f"Imported {len(prices)} US prices, skipped {excluded} outside US "
                          f"and {duplicates} duplicate rows.")

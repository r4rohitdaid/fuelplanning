import csv
from decimal import Decimal
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from .management.commands.import_prices import HEADER
from .models import FuelPrice


class PriceTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "prices.csv"
        self.row = ["7", "Station", "I-44, Exit 283", "Big Cabin", "OK", "307", "3.00733333"]

    def load_rows(self, *rows):
        with self.path.open("w", newline="", encoding="utf-8-sig") as output:
            csv.writer(output).writerows([HEADER, *rows])
        call_command("import_prices", str(self.path), stdout=StringIO())

    def test_repeated_import_preserves_distinct_us_prices(self):
        canada = ["8", "Other", "Main", "Toronto", "ON", "1", "4.00"]
        for _ in range(2):
            self.load_rows(self.row, self.row, canada, self.row[:-1] + ["3.50"])
        self.assertEqual(list(FuelPrice.objects.order_by("retail_price")
                              .values_list("retail_price", flat=True)),
                         [Decimal("3.00733333"), Decimal("3.50")])

    def test_bad_replacement_preserves_previous_snapshot(self):
        self.load_rows(self.row)
        for bad in ([], [self.row, self.row[:-1] + ["NaN"]], [self.row[:-1]]):
            with self.assertRaises(CommandError):
                self.load_rows(*bad)
            self.assertEqual(FuelPrice.objects.get().opis_id, 7)

    def test_health(self):
        self.load_rows(self.row)
        self.assertEqual(self.client.get("/api/health/").json(),
                         {"status": "ok", "fuel_price_records": 1})
        self.assertEqual(self.client.post("/api/health/").status_code, 405)

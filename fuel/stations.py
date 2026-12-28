import csv
import re
from collections import defaultdict
from functools import lru_cache

from django.conf import settings
from django.db.models import Max
from .models import FuelPrice

CHAINS = {
    "FLYING J": "PILOT", "PILOT": "PILOT", "KWIK TRIP": "KWIK", "KWIK STAR": "KWIK",
    "PETRO STOPPING": "TA", "TA": "TA", "LOVES": "LOVES", "CIRCLE K": "CIRCLE K",
    **{k:k for k in "BUCEES SPEEDWAY CASEYS ALLSUPS SHEETZ WAWA MAVERIK RUTTERS".split()},
}


def normalize(text):
    return re.sub("[^A-Z0-9]", "", text.upper())


@lru_cache(maxsize=1)
def directory():
    locations = defaultdict(set)
    with (settings.BASE_DIR / "data/stations.csv").open(encoding="utf8", newline="") as f:
        for row in csv.DictReader(f):
            key = row["chain"], row["state"], normalize(row["city"])
            point = float(row["longitude"]), float(row["latitude"])
            locations[key, int(row["store"])].add(point)
            locations[key, None].add(point)
    return locations


def match(name, state, city):
    name = name.upper().replace("'", "").replace("-", "")
    chain = next((v for k,v in CHAINS.items() if (name+" ").startswith(k+" ")), None)
    if not chain:
        return None
    number = re.search(r"#\s*(\d+)", name)
    if not number and chain != "TA":
        return None
    store = int(number.group(1)) if number else None
    options = directory().get(((chain, state, normalize(city)), store), ())
    return next(iter(options)) if len(options) == 1 else None


def available():
    # A fresh snapshot gets new primary keys even if imported by another process.
    return _load(FuelPrice.objects.aggregate(Max("id"))["id__max"])


@lru_cache(maxsize=1)
def _load(snapshot_id):
    stations = {}
    for row in FuelPrice.objects.order_by("retail_price", "id").values():
        key = row["opis_id"]
        if key in stations:
            continue
        point = match(row["name"], row["state"], row["city"])
        if point:
            stations[key] = dict(opis_id=key, name=row["name"], address=row["address"],
                                 city=row["city"], state=row["state"], point=point,
                                 price=row["retail_price"])
    return list(stations.values())

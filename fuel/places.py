"""Offline US postal code and city lookup using GeoNames US.zip."""
from collections import defaultdict
from functools import lru_cache
from statistics import median
from zipfile import ZipFile

from django.conf import settings

from .management.commands.import_prices import US_STATES


def clean(name):
    return " ".join(name.lower().replace(".", "").split())


@lru_cache(maxsize=1)
def index():
    cities = defaultdict(list)
    states = defaultdict(set)
    places = {}
    with ZipFile(settings.BASE_DIR / "data/US.zip") as archive:
        for row in archive.read("US.txt").decode().splitlines():
            fields = row.split("\t")
            code, city, state_name, state = fields[1:5]
            if state not in US_STATES or not all(fields[9:11]):
                continue
            point = (float(fields[10]), float(fields[9]))
            places[code] = point
            name = clean(city)
            cities[name, state].append(point)
            states[name].add(state)
            places[clean(state_name)] = state
    for (name, state), points in cities.items():
        center = tuple(map(median, zip(*points)))
        places[name, state] = min(points, key=lambda p: sum((a-b)**2 for a,b in zip(p,center)))
    return places, states


def resolve(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 120:
        raise ValueError("Provide a US city and state or five-digit ZIP code.")
    places, states = index()
    name = clean(value)
    if len(name) == 5 and name.isdigit() and name in places:
        return places[name]
    city, sep, region = name.partition(",")
    city, region = city.strip(), region.strip()
    if sep:
        state = places.get(region, region.upper())
    else:
        options = states.get(city, set())
        if len(options) > 1:
            raise ValueError("Include the state for this city.")
        state = next(iter(options), "")
    if (city, state) not in places:
        raise ValueError("Unknown US location. Try City, ST or a five-digit ZIP code.")
    return places[city, state]

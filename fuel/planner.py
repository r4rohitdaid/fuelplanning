"""Purchases on a fixed path. Keep the fuel balance in miles of range."""
from decimal import Decimal, ROUND_HALF_UP

RANGE = 500
MPG = 10


class Unreachable(ValueError):
    pass


def purchases(stations, finish, capacity=RANGE):
    """Stations are in route order with a mile marker and decimal price."""
    remaining = Decimal(capacity)
    last = Decimal(0)
    stops = []
    total = Decimal(0)
    for i, station in enumerate(stations):
        here = Decimal(str(station["mile"]))
        remaining -= here - last
        last = here
        if remaining < 0:
            raise Unreachable("No reachable fuel stop on this route.")
        # Only carry expensive fuel until the first cheaper pump or the finish.
        target = min(Decimal(capacity), Decimal(str(finish)) - here)
        for other in stations[i + 1:]:
            gap = Decimal(str(other["mile"])) - here
            if gap >= target:
                break
            if other["price"] < station["price"]:
                target = gap
                break
        if remaining >= target:
            continue
        gallons = (target - remaining) / MPG
        remaining = target
        cost = gallons * station["price"]
        total += cost
        stops.append({**station, "gallons": gallons, "cost": cost})
    if Decimal(str(finish)) - last > remaining:
        raise Unreachable("No reachable fuel stop before the destination.")
    return stops, total


def money(value):
    return float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

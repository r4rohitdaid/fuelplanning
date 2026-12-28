from itertools import accumulate
from .planner import purchases, money, Unreachable, MPG, RANGE
from .routing import candidates, route
from .stations import available


def trip(start, end):
    line, legs = route((start, end))
    distance = legs[0]
    visits = []
    if distance > RANGE:
        # Leave room for detours in the first pass. Check actual driving legs below.
        for radius, limit in [(1, 490), (3, 490), (5, RANGE)]:
            nearby = candidates(line, distance, available(), radius)
            try:
                visits, _ = purchases(nearby, distance, limit)
                break
            except Unreachable:
                if limit == RANGE:
                    raise
        points = tuple(s["point"] for s in visits)
        line, legs = route((start, *points, end))
        distance = sum(legs)
        visits = [{**station, "mile": mile} for station, mile in zip(visits, accumulate(legs))]
    if any(d > RANGE for d in legs):
        raise Unreachable("The verified driving route has a leg over 500 miles.")
    stops, total = purchases(visits, distance)
    return {
        "distance_miles": round(distance, 3),
        "starting_gallons": RANGE // MPG,
        "gallons_used": round(distance / MPG, 4),
        "gallons_purchased": round(float(sum(s["gallons"] for s in stops)), 4),
        "total_cost_usd": money(total),
        "stops": [
            dict(opis_id=s["opis_id"], name=s["name"], address=s["address"],
                 city=s["city"], state=s["state"], longitude=s["point"][0],
                 latitude=s["point"][1], mile=round(s["mile"], 3),
                 price_per_gallon=float(s["price"]), gallons=round(float(s["gallons"]), 4),
                 cost_usd=money(s["cost"])) for s in stops
        ],
        "geometry": {"type": "LineString", "coordinates": line},
        "attribution": "OSRM / OpenStreetMap contributors, GeoNames, All The Places",
    }

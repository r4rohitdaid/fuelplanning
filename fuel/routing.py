import gzip
import json
import math
import os
import threading
import time
import ssl

import certifi
from functools import lru_cache
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from .planner import Unreachable

BASE = os.environ.get("OSRM_URL", "https://routing.openstreetmap.de/routed-car")
METERS = 1609.344
_lock = threading.Lock()
_last_call = 0
_context = ssl.create_default_context(cafile=certifi.where())


class RoutingError(Exception):
    pass


def decode_line(encoded):
    """OSRM polyline uses signed deltas and five decimal places, latitude first."""
    coords = []
    values = [0, 0]
    index = 0
    while index < len(encoded):
        for axis in (0, 1):
            delta = shift = 0
            while True:
                chunk = ord(encoded[index]) - 63
                index += 1
                if not 0 <= chunk <= 63 or shift > 30:
                    raise RoutingError
                delta |= (chunk & 31) << shift
                if chunk < 32:
                    break
                shift += 5
            values[axis] += (delta >> 1) ^ -(delta & 1)
        coords.append([values[1] / 100000, values[0] / 100000])
    return coords


@lru_cache(maxsize=48)
def route(points):
    global _last_call
    coords = ";".join(f"{x:.6f},{y:.6f}" for x, y in points)
    url = f"{BASE}/route/v1/driving/{coords}?overview=full&geometries=polyline&steps=false"
    req = Request(url, headers={"User-Agent": "USFuelRoutePlanner/1.0 (Django assessment)",
                                "Accept-Encoding": "gzip"})
    with _lock:
        time.sleep(max(0, _last_call + 1.05 - time.monotonic()))
        _last_call = time.monotonic()
    try:
        with urlopen(req, timeout=15, context=_context) as res:
            raw = res.read()
            data = json.loads(gzip.decompress(raw) if res.headers.get("Content-Encoding") == "gzip" else raw)
        if data.get("code") in ("NoRoute", "NoSegment"):
            raise Unreachable("No driving route found.")
        result = data["routes"][0]
        line = decode_line(result["geometry"])
        legs = [float(leg["distance"]) / METERS for leg in result["legs"]]
        if len(legs) != len(points)-1 or len(line) < 2 or any(
                len(p) != 2 or not (-180 <= p[0] <= 180 and -90 <= p[1] <= 90)
                for p in line) or any(
                d < 0 or not math.isfinite(d) for d in legs):
            raise RoutingError
        if any(w["distance"] > 350 for w in data["waypoints"][1:-1]):
            raise Unreachable("A station is too far from a routable road.")
        return line, legs
    except HTTPError as exc:
        if exc.code == 400 and b"NoRoute" in exc.read():
            raise Unreachable("No driving route found.") from exc
        raise RoutingError from exc
    except Unreachable:
        raise
    except (OSError, EOFError, KeyError, ValueError, TypeError, IndexError, AttributeError) as exc:
        raise RoutingError from exc


def candidates(line, length, stations, radius=2):
    """Project stations onto nearby road segments, using a local grid in degrees."""
    grid = {}
    for station in stations:
        x, y = station["point"]
        grid.setdefault((math.floor(x*5), math.floor(y*5)), []).append(station)
    best = {}
    distance = 0
    for (x, y), (u, v) in zip(line, line[1:]):
        scale = 69.1 * math.cos(math.radians((y+v)/2))
        dx, dy = (u-x)*scale, (v-y)*69.1
        segment = math.hypot(dx, dy)
        if not segment:
            continue
        for i in range(math.floor((min(x,u)-radius/scale)*5), math.floor((max(x,u)+radius/scale)*5)+1):
            for j in range(math.floor((min(y,v)-radius/69)*5), math.floor((max(y,v)+radius/69)*5)+1):
                for station in grid.get((i,j), ()):
                    a,b = station["point"]
                    ax, ay = (a-x)*scale, (b-y)*69.1
                    t = min(1, max(0, (ax*dx+ay*dy)/segment**2))
                    offset = math.hypot(ax-t*dx, ay-t*dy)
                    key = station["opis_id"]
                    if offset <= radius and (key not in best or offset < best[key][0]):
                        best[key] = offset, distance+t*segment, station
        distance += segment
    if not distance:
        raise RoutingError
    return sorted(({**s, "mile": along*length/distance} for _, along,s in best.values()),
                  key=lambda s: s["mile"])

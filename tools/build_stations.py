"""Extract small local lookup table from All The Places GeoJSON chain files."""
import csv
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
SOURCES = {
    "loves_us": "LOVES", "kwik_trip": "KWIK", "speedway_us": "SPEEDWAY",
    "pilot_flying_j": "PILOT", "travelcenters_of_america_us": "TA",
    "rutters_us": "RUTTERS", "maverik": "MAVERIK", "sheetz": "SHEETZ",
    "caseys_general_store_us": "CASEYS", "circle_k": "CIRCLE K",
    "allsups_yesway_us": "ALLSUPS", "wawa": "WAWA", "bucees_us": "BUCEES",
}


def build():
    rows = set()
    for source, chain in SOURCES.items():
        features = json.loads((DATA / (source + ".geojson")).read_bytes())["features"]
        for feature in features:
            props = feature["properties"]
            city = props.get("addr:city")
            state = props.get("addr:state")
            ref = str(props.get("ref", "")).split("_")[0]
            if not city or not state or not ref.isdigit() or not feature["geometry"]:
                continue
            lon, lat = feature["geometry"]["coordinates"][:2]
            if -180 < lon < -65 and 18 < lat < 73:
                rows.add((chain, state, city.upper(), int(ref), lon, lat))
    with (DATA / "stations.csv").open("w", encoding="utf-8", newline="") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(["chain", "state", "city", "store", "longitude", "latitude"])
        writer.writerows(sorted(rows))


if __name__ == "__main__":
    build()

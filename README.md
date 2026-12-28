# Fuelplanning
Fuel Route Planner - A Django API for planning fuel stops on US road trips


# Fuel Route Planner

A Django API that helps drivers decide where to buy fuel on a US road trip. Enter two cities or ZIP codes to get a driving route, an interactive map, and a list of fuel stops with the gallons to buy and estimated cost at each stop.

## Example trip

In one run from **Chicago, IL to Denver, CO**, the driver traveled **1,006.8 miles** and bought **50.68 gallons** for **$152.58**.

| Stop | Mile | Price per gallon | Purchase |
| --- | ---: | ---: | ---: |
| KWIK STAR #932, Altoona, IA | 321.7 | $2.959 | $95.18 |
| Maverik Country Store #715, Big Springs, NE | 814.3 | $3.101 | $57.40 |

The vehicle starts with 50 gallons, travels 10 miles per gallon and can cover 500 miles on a full tank. This trip used 100.68 gallons. The first 50 were already in the tank, so the total covers only the fuel bought along the way. A trip of 500 miles or less can cost **$0 in new purchases**.

## Run locally
These commands use **Git Bash on Windows**. The project was tested with Python 3.13.3, Django 6.1.4 and SQLite. You need internet access for driving directions and map tiles.

### 1. Get the project
```bash
git clone https://github.com/r4rohitdaid/fuelplanning.git
cd fuelplanning
```

If you already have the project, open Git Bash in the folder containing `manage.py` and skip cloning.
### 2. Set up Python and load the prices
```bash
python -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py import_prices
```

If you already have a working virtual environment, skip the first command. For a virtual environment created with uv that has no pip, use `uv pip install -r requirements.txt` instead of the pip command.
Django creates `db.sqlite3` in the project folder. The import replaces the existing price records with the supplied US prices. The station coordinates and ZIP code lookup are included.
### 3. Start the server

```bash
python manage.py runserver
```
Open [the health endpoint](http://127.0.0.1:8000/api/health/) in your browser. With the supplied data, you should see this response.

```json
{"status": "ok", "fuel_price_records": 7505}
```
On later runs, activate the environment and start the server. Press **Ctrl+C** to stop it.

## Plan a trip
Keep the server running. In a second Git Bash window, run this command to save the full response and print a short summary.

```bash
curl -sS http://127.0.0.1:8000/api/routes/ \
  -H 'Content-Type: application/json' \
  -d '{"start":"Chicago, IL","finish":"Denver, CO"}' \
  -o trip.local.json
python -c "import json; t=json.load(open('trip.local.json')); print(json.dumps({k:v for k,v in t.items() if k!='geometry'}, indent=2))"
```
Open the returned **`map_url`** in your browser to see the route and numbered stops. The link lasts up to one hour and can expire sooner if you restart the server.

**Using Postman in VS Code?** Import the [Postman collection](postman/FuelPlanner.postman_collection.json), select **Two fuel stops** and click **Send**. To try another trip, change `start` and `finish` under **Body → raw → JSON**. Use a city and state such as `"Boston, MA"` or a five-digit ZIP code such as `"02108"`. Keep ZIP codes in quotes to preserve leading zeros.

## API reference

| Method | Path | What it returns |
| --- | --- | --- |
| GET | `/api/health/` | Server status and number of imported fuel price records |
| POST | `/api/routes/` | Driving distance, fuel purchases, stops, route coordinates and a map link |
| GET | `/maps/<token>/` | Interactive map for a saved trip. Use the link from the route response. |

### Reading the route response

| Field | Meaning |
| --- | --- |
| `distance_miles` | Driving distance including the planned stops |
| `starting_gallons` | Fuel in the tank before departure |
| `gallons_used` | Fuel needed for the whole trip |
| `gallons_purchased`, `total_cost_usd` | Fuel bought on the road and its total price in US dollars |
| `stops` | Each station's name, address, location, mile marker, price, gallons and cost |
| `geometry.coordinates` | Points used to draw the route. Each pair is longitude followed by latitude. |
| `map_url`, `map_expires_in_seconds` | Link to the map and how long it stays available |

### Common errors

| Status | What to do |
| --- | --- |
| 400 | Check the JSON and use two different US locations. Include the state for ambiguous cities. |
| 404 | Request the trip again to get a new map link. |
| 405 | Use POST for `/api/routes/`. Opening it in a browser sends GET. |
| 415 | Set the request header to `Content-Type: application/json` and send a raw JSON body. |
| 422 | The planner could not verify a plan within the 500-mile range. Check station coverage or try another route. |
| 502 | The routing service is unavailable. Try again later. |

## How the planner chooses stops

1. [places.py](fuel/places.py) looks up the start and finish locally using [US ZIP code data](data/US.zip).
2. [routing.py](fuel/routing.py) requests a driving route from OSRM. [stations.py](fuel/stations.py) matches fuel prices to [station coordinates](data/stations.csv) and keeps the lowest matched price per station ID.
3. [trips.py](fuel/trips.py) looks for stations within one mile of the route. If it cannot find a feasible plan, it widens the search to three miles and then five.
4. [planner.py](fuel/planner.py) checks for a cheaper station within reach. If it finds one, it buys only enough to get there. Otherwise, it buys enough to reach the destination or fill the tank, whichever takes less fuel.
5. For trips over 500 miles, the app requests directions through the selected stops, checks the driving distance between stops and recalculates purchases.

An uncached trip uses **one routing request for a short trip and at most two for a longer trip**. The browser loads the map tiles separately.

## Data and limitations

The [supplied price file](fuel-prices-for-be-assessment.csv) contains station names, addresses and prices but lacks coordinates. Of 6,626 distinct US station IDs, 1,985 match a single location in the included directory. The planner can miss a cheaper station or fail to find a reachable stop where coverage is limited.

Prices come from a saved file and may differ from current pump prices. The planner compares stations along the selected route. It does not compare every possible road or check commercial truck restrictions.

## Tests
Run the tests from the project folder with the virtual environment active.

```bash
python manage.py test
```

## Data sources and services
- [GeoNames](https://www.geonames.org/) supplies US place and ZIP code locations under CC BY 4.0.
- [All The Places](https://www.alltheplaces.xyz/) supplies store coordinates under CC0.
- [OSRM](https://routing.openstreetmap.de/about.html) provides driving directions using OpenStreetMap data. Use the public server for light testing.
- [Leaflet](https://leafletjs.com/) displays the map with tiles from [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).

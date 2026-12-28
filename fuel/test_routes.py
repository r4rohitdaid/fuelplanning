from decimal import Decimal
from unittest.mock import patch

from django.test import SimpleTestCase

from .places import resolve
from .planner import purchases, Unreachable
from .routing import candidates, RoutingError
from .stations import match


class PlannerTests(SimpleTestCase):
    def test_cheaper_next_station(self):
        stops, cost = purchases([{"price": Decimal(4), "mile": 400},
                                 {"price": Decimal(3), "mile": 600}], 900)
        self.assertEqual([s["gallons"] for s in stops], [10, 30])
        self.assertEqual(cost, 130)

    def test_exact_range_and_gap(self):
        self.assertEqual(purchases([], 500), ([], 0))
        with self.assertRaises(Unreachable):
            purchases([], 501)
        with self.assertRaises(Unreachable):
            purchases([{"price": Decimal(3), "mile": 501}], 520)

    def test_initial_fuel_carries_past_expensive_station(self):
        stops, cost = purchases([{"price": Decimal(4), "mile": 100},
                                 {"price": Decimal(3), "mile": 450}], 600)
        self.assertEqual([s["mile"] for s in stops], [450])
        self.assertEqual(cost, 30)

    def test_equal_prices_and_rounding(self):
        from .planner import money
        stops, cost = purchases([{"price": Decimal("3.005"), "mile": 300},
                                 {"price": Decimal("3.005"), "mile": 400}], 510)
        self.assertEqual(len(stops), 1)
        self.assertEqual(money(cost), 3.01)

    def test_station_lookup(self):
        self.assertTrue(match("KWIK TRIP #796", "WI", "Tomah"))
        self.assertIsNone(match("KWIK TRIP #796", "IL", "Chicago"))
        self.assertIsNone(match("UNKNOWN #796", "WI", "Tomah"))

    def test_places(self):
        self.assertEqual(resolve("Boston, MA"), resolve("Boston, Massachusetts"))
        self.assertLess(resolve("90210")[0], -118)
        for name in ("Springfield", "Toronto, ON", "", None, "London, UK"):
            with self.assertRaises(ValueError):
                resolve(name)

    def test_polyline(self):
        from .routing import decode_line
        self.assertEqual(decode_line("_p~iF~ps|U_ulLnnqC"), [[-120.2, 38.5], [-120.95, 40.7]])

    def test_projection(self):
        stops = candidates([(-90, 40), (-89, 40)], 60, [
            {"opis_id": 1, "point": (-89.5, 40.001)},
            {"opis_id": 2, "point": (-89.5, 41)}])
        self.assertEqual(len(stops), 1)
        self.assertAlmostEqual(stops[0]["mile"], 30)


class RouteTests(SimpleTestCase):
    def send(self, **kwargs):
        return self.client.post("/api/routes/", kwargs or {
            "start": "Chicago, IL", "finish": "Denver, CO"}, content_type="application/json")

    @patch("fuel.trips.route")
    def test_validation(self, route):
        for body in ({"start": "Chicago, IL"}, {"start": "London, UK", "finish": "10001"},
                     {"start": "10001", "finish": "10001"}):
            self.assertEqual(self.send(**body).status_code, 400)
        self.assertEqual(self.client.get("/api/routes/").status_code, 405)
        self.assertEqual(self.client.post("/api/routes/").status_code, 415)
        route.assert_not_called()

    @patch("fuel.trips.route")
    def test_short(self, route):
        route.return_value = ([[-85, 40], [-84, 40]], [100])
        result = self.send().json()
        self.assertEqual(result["total_cost_usd"], 0)
        self.assertEqual(result["stops"], [])
        page = self.client.get(result["map_url"])
        self.assertContains(page, "starting tank")
        self.assertEqual(page.headers["Referrer-Policy"], "strict-origin")
        self.assertContains(page, "referrerPolicy:'strict-origin'")
        self.assertEqual(route.call_count, 1)
        self.assertEqual(self.client.get("/maps/missing/").status_code, 404)

    @patch("fuel.trips.available")
    @patch("fuel.trips.route")
    def test_recalculate_with_detour(self, route, stations):
        stations.return_value = [dict(opis_id=1, name="Test Fuel", city="Town", state="IL",
                                      address="Exit 3", price=Decimal("3"), point=(-90, 40))]
        line = [[-95, 40], [-85, 40]]
        route.side_effect = [(line, [600]), (line, [306, 304])]
        result = self.send().json()
        self.assertEqual(result["gallons_purchased"], 11)
        self.assertEqual(result["total_cost_usd"], 33)
        self.assertEqual(result["stops"][0]["mile"], 306)
        self.assertContains(self.client.get(result["map_url"]), "Test Fuel")
        self.assertEqual(route.call_count, 2)

    @patch("fuel.trips.available", return_value=[])
    @patch("fuel.trips.route")
    def test_errors(self, route, stations):
        route.return_value = ([[-95, 40], [-85, 40]], [650])
        self.assertEqual(self.send().status_code, 422)
        route.side_effect = RoutingError()
        self.assertEqual(self.send().status_code, 502)

import json
import secrets

from django.core.cache import cache
from django.http import JsonResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from .models import FuelPrice
from .places import resolve
from .planner import Unreachable
from .routing import RoutingError
from .trips import trip


@require_GET
def health(request):
    return JsonResponse({"status": "ok", "fuel_price_records": FuelPrice.objects.count()})


@require_POST
def routes(request):
    if request.content_type != "application/json":
        return JsonResponse({"error": "Send application/json."}, status=415)
    try:
        body = json.loads(request.body)
        if not isinstance(body, dict):
            raise ValueError("Expected a JSON object.")
        start, end = resolve(body.get("start")), resolve(body.get("finish"))
        if start == end:
            raise ValueError("Choose different locations.")
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    try:
        result = trip(start, end)
    except Unreachable as exc:
        return JsonResponse({"error": str(exc)}, status=422)
    except RoutingError:
        return JsonResponse({"error": "Routing service unavailable. Try again later."}, status=502)
    token = secrets.token_hex(16)
    result.update(start=body["start"], finish=body["finish"])
    cache.set("map:" + token, result, 3600)
    result["map_url"] = request.build_absolute_uri(reverse("map", args=[token]))
    result["map_expires_in_seconds"] = 3600
    return JsonResponse(result)


@require_GET
def route_map(request, token):
    plan = cache.get("map:" + token)
    if not plan:
        return JsonResponse({"error": "Map expired or missing. Request the trip again."}, status=404)
    response = render(request, "fuel/map.html", {"plan": plan})
    # Identify the site to the tile server without sharing the private map URL.
    response["Referrer-Policy"] = "strict-origin"
    return response

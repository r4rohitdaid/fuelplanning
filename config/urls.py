from django.urls import path

from fuel import views

urlpatterns = [
    path("api/health/", views.health),
    path("api/routes/", views.routes),
    path("maps/<str:token>/", views.route_map, name="map"),
]

from django.db import models


class FuelPrice(models.Model):
    opis_id = models.PositiveIntegerField(db_index=True)
    name = models.CharField(max_length=150)
    address = models.CharField(max_length=255)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=2, db_index=True)
    rack_id = models.PositiveIntegerField()
    retail_price = models.DecimalField(max_digits=12, decimal_places=8)

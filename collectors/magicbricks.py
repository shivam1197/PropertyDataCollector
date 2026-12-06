from collectors.base import Adapter

adapter = Adapter("magicbricks", "Magicbricks", "Terms require permission for bots and scrapers", {
    "listing_id": ("property_id",), "url": ("property_url",), "price": ("total_price",),
    "area": ("area_value",), "area_unit": ("area_units",), "bhk": ("bedroom_count",),
    "project": ("project_name",), "locality": ("locality_name",),
})

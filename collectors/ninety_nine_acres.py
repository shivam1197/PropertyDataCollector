from collectors.base import Adapter

adapter = Adapter("99acres", "99acres", "HTTP 403 for homepage, robots and terms", {
    "listing_id": ("PROP_ID",), "url": ("PROP_URL",), "price": ("PRICE",),
    "area": ("AREA",), "area_unit": ("AREA_UNIT",), "city": ("CITY",),
    "locality": ("LOCALITY",), "bhk": ("BEDROOM_NUM",),
})

from collectors.base import Adapter

adapter = Adapter("housing", "Housing.com", "No authorized collection route verified", {
    "listing_id": ("listingId",), "url": ("listingUrl",), "price": ("priceDisplay",),
    "area": ("areaValue",), "area_unit": ("areaUnit",), "project": ("projectName",),
    "sub_locality": ("subLocality",), "bhk": ("bedrooms",),
})

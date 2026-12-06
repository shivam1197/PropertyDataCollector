from collectors.base import Adapter

adapter = Adapter("nobroker", "NoBroker", "No authorized collection route verified", {
    "listing_id": ("id",), "url": ("listingURL",), "price": ("salePrice",),
    "built_up_sqft": ("builtUpAreaSqft",), "bhk": ("propertyBhk",),
    "project": ("buildingName",), "published_at": ("createdAt",),
})

from collectors.base import Adapter

adapter = Adapter("squareyards", "Square Yards", "Terms restrict automated extraction", {
    "listing_id": ("propertyId",), "url": ("propertyUrl",), "price": ("askingPrice",),
    "area": ("saleableArea",), "area_unit": ("saleableAreaUnit",),
    "project": ("societyName",), "bhk": ("configuration",),
})

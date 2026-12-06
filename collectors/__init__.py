from collectors import dda, housing, magicbricks, ninety_nine_acres, nobroker, squareyards

ADAPTERS = {module.adapter.source: module.adapter for module in (
    housing, squareyards, magicbricks, ninety_nine_acres, nobroker, dda,
)}

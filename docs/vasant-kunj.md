# Vasant Kunj residential auction records

The CSVs in `data/published/` transcribe the property facts for Vasant Kunj
from three public Delhi Development Authority (DDA) auction schedules. The
source PDFs remain authoritative. Import the files separately because each
scheme has a different auction window. The reports measure published reserve
prices. They do not establish realized sale prices, current availability or
private resale asking prices.

| Schedule | Vasant Kunj rows | Area as published | Source |
| --- | ---: | --- | --- |
| DDA Special Housing Scheme 2025 | 13 schedule rows, 12 in scope after withdrawal | Square metres, area definition unspecified | [Official flat list](https://eservices.dda.org.in/public/uploads/scheme_docs/DSHS25/Flat_list_of_DDA_Special_Housing_Scheme_2025_e-Auction.pdf) |
| DDA Premium Housing Scheme 2025 | 2 | Plinth in square metres | [Official flat list, rows 151–152](https://eservices.dda.org.in/public/uploads/EAUCDDAPHS2025/List_of_Flats_and_Garages__with_eAuction_Event_IDs_.pdf) |
| DDA Premium Housing Scheme 2026 | 1 | Plinth in square metres | [Official flat list, row 21](https://eservices.dda.org.in/public/uploads/scheme_docs/DPHS26/list_of_flats_and_garages_dda_premium_housing_scheme_2026.pdf) · [Launch circular](https://eservices.dda.org.in/public/uploads/scheme_docs/DPHS26/circular_launch_of_dda_premium_housing_scheme_2026_online_scheme_through_e-auction.pdf) |

A 14 February 2025 circular excludes the fifth-floor flat in Cluster 4, Block A.
The CSV identifies the matching original schedule row, A5-55, by flat, floor,
cluster and block. The two documents use different event identifiers. That row
is retained in the raw audit with withdrawal status and excluded from the
primary comparison. [Withdrawal circular](https://eservices.dda.org.in/public/uploads/ddahs24/eauction/Circular%20removal%20of%20one%20flat%20in%20Vasant%20kunj%20from%20e-auction%202025%20dated%2014.02.2025.dat)

The 2026 ID `DPHS26-21` refers to the scheme and source row number. The older
rows use the event identifier printed on the schedules. No BHK values,
coordinates, bidder details or realized transaction prices were inferred.
Floor and area reflect the schedule. The Special scheme's area definition
stays unspecified; its calculated unit prices are excluded from
like-for-like price-per-square-foot statistics.

```sh
for scheme in 2025-special 2025-premium 2026-premium; do
  run=$(python cli.py --config config.vasant-kunj.yaml collect \
    --import dda="data/published/dda-vasant-kunj-${scheme}.csv")
  python cli.py export --run "$run" --format excel
done
```

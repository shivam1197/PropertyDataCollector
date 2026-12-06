# Source access review

Checked on 2026-12-06 using ordinary HTTPS requests for the public homepage,
robots.txt and terms. Homepage structured markup only establishes that some
static HTML was received. It does not establish that listing payloads are
available or authorized. No listing endpoints or private APIs were queried.
No verified royalty-free or provider-authorized feed was identified for this
experiment.

| Source | HTTPS results and observed structure | Collection decision |
| --- | --- | --- |
| Housing.com | Homepage, robots and terms returned 200. Static homepage HTML contains two JSON-LD blocks. The wildcard rules disallow multiple search routes including `/*/*/search*` and `/in/buy/project-search/*`. The terms describe site content ownership. | Authorization for the locality workflow was not established. Authorized import only. [Terms](https://housing.com/terms-of-use) · [Robots](https://housing.com/robots.txt) |
| Square Yards | Homepage, robots and terms returned 200. Static homepage HTML contains JSON-LD. Robots disallows `/resale/search*` and `/rental/search*`. Terms restrict robots, spiders and automated acquisition, and discuss prior express written permission. | Restricted. Authorized import only. [Terms](https://www.squareyards.com/terms) · [Robots](https://www.squareyards.com/robots.txt) |
| Magicbricks | Homepage, robots and terms returned 200. Static homepage HTML contains JSON-LD. Robots lists restrictions for property routes, including `/property/` in a rules group. Terms prohibit bots and scrapers without permission. | Restricted. Authorized import only. [Terms](https://property.magicbricks.com/terms/terms.html) · [Robots](https://www.magicbricks.com/robots.txt) |
| 99acres | Homepage, robots and checked terms route returned HTTP 403 Access Denied. Listing structure and current terms could not be verified. | Access denied. Authorized import only. [Terms route checked](https://www.99acres.com/terms-and-conditions) · [Robots](https://www.99acres.com/robots.txt) |
| NoBroker | Homepage, robots and terms returned 200. Static homepage HTML contains JSON-LD and embedded app state. Robots disallows `/property/listing/` and `/search-hs`. Terms restrict commercial exploitation and describe measurements, prices and locations as approximate. | Authorization for the locality workflow was not established. Authorized import only. [Terms](https://www.nobroker.in/terms-and-condition) · [Robots](https://www.nobroker.in/robots.txt) |

Playwright was unnecessary for policy review. It is available for future
explicitly permitted JavaScript-only routes. No renderer, CAPTCHA handling,
account login, hidden API discovery or browser fallback is used for these sites.
The Scrapy robots parser and HTTPX transport support independently authorized
machine-readable HTTPS feeds supplied by the operator. That path checks robots,
does not follow redirects, stops on access denials, and retries selected transient
failures. Live feed behavior was exercised against mock endpoints only.

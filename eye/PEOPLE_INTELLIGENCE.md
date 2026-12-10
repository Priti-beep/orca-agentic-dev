# EYE People Intelligence

This feature branch adds a public-professional research path to EYE. It is designed for research about public-facing professional work, not private-person surveillance.

## Text research

Use natural-language prompts such as:

- `Who is [name]? Find their public professional background.`
- `Professional profile of [name], including public roles and portfolio.`
- `Publications by [name] and conference talks.`
- `Find public work-related profiles for [name] at [organization].`

The search path looks for public professional biographies, work history, public portfolio pages, public GitHub activity, publications, interviews and conference material. A matching name is only a lead: verify the person's role, organization and dates against the original source. Do not merge records based on name alone.

## Image provenance (local portable module)

`eye/portable/eye_core/vision.py` exposes `provenance_hints(path)`. It provides:

- SHA-256 file hash and basic image dimensions.
- A deliberately limited EXIF allowlist (timestamp, software and orientation only).
- Optional OCR text and candidate search phrases for visible text, logos or watermarks.
- Explicit limitations: no face recognition, facial identity matching, GPS extraction, device serial extraction or private-account discovery.

OCR and metadata are clues, not proof of source or authenticity. A search result containing the same phrase does not prove that it is the original image source.

The current Discord slash-command Worker accepts text queries only. Image provenance is available as a local Python skill but is not yet wired to Discord attachment ingestion. That integration requires a separate attachment-aware Discord command and bounded image download handling.

## Safety and evidence rules

- Use public, work-related information relevant to the stated research question.
- Do not search for home addresses, private phone numbers, personal email addresses, private accounts, family details or real-time location.
- Do not identify an unknown person from a face or compare faces to find a match.
- Do not infer sensitive personal traits.
- Preserve source URLs and snippets; distinguish source claims from verified facts.
- State when results are ambiguous, stale, conflicting or absent.
- Public search coverage is incomplete and is not a whole-internet search.

## Current implementation status

- [x] Worker routes explicit people/professional queries to professional search terms.
- [x] Portable research engine supports public professional search terms.
- [x] Portable vision module provides privacy-limited metadata and OCR provenance hints.
- [ ] Discord attachment ingestion and image provenance workflow.
- [ ] Automated tests for routing, safeguards, OCR handling and report formatting.
- [ ] Merge and production deployment after review.


## Recursive deep research

The Discord Worker now has a bounded recursive research path for Indian vehicle registration queries:

1. Normalize the registration format and detect the registration-query intent.
2. Run a first wave of exact-number and official-domain public searches.
3. Deduplicate URLs and open a limited number of publicly accessible pages only on allowlisted government transport domains.
4. Extract page titles, descriptions and text locally, then derive a small follow-up query set from evidence found on official pages.
5. Run additional search levels with hard limits on query count, depth, page count and extracted text.
6. Return source links and a clear statement of what was and was not verified.

The Worker does not submit forms, bypass OTP/CAPTCHA, log in, scrape restricted services, or query unofficial owner-lookup/data-broker sites. It does not return names, addresses, phone numbers, GPS history or other private owner details. Other public search results are shown as source leads only, without copying snippets that might expose personal data.

Official citizen access can be limited and authenticated. MoRTH's data-sharing policy describes limited non-sensitive citizen access, while more detailed datasets are restricted to eligible entities and purposes. See the official [National Register data access policy](https://morth.nic.in/sites/default/files/Policy_for_providing_access_to_information_from_National.pdf) and [2025 data-sharing policy](https://www.morth.gov.in/sites/default/files/circulars_document/Data-Sharing-policy-20082025-merged.pdf).

## Current deep-research limits

- Maximum 3 search levels for vehicle registrations.
- Maximum 12 distinct search queries.
- Maximum 8 official public pages opened.
- Only public HTML pages on allowlisted government transport domains are opened.
- Search-engine indexing can be incomplete; no-result is not proof that a vehicle or record does not exist.
- This is not a live official RC verification API. The user must complete any required official verification manually.


## Adaptive deep research for all text domains

The Worker also uses an adaptive research loop for professional people queries and general business/topic queries:

- Starts with domain-specific query seeds.
- Deduplicates queries and URLs.
- Opens only public HTML result pages, with bounded response sizes and timeouts.
- For people research, searches and opens only professional/publication-oriented host domains (for example professional profiles, code portfolios, scholarly identifiers and publication platforms).
- Derives a small number of follow-up searches from page titles, descriptions and extracted public page text.
- Stops when it reaches a maximum of 3 levels, 12 queries, 8 pages, or source saturation/no new relevant results.
- Reports the research trail and stopping reason, with source links rather than asserting that search snippets are verified facts.

Vehicle research remains a separate specialist path: it prioritizes official government transport domains and does not expose owner identity or private contact/location information.

These are hard resource and safety bounds, not a promise that every subject will have three productive levels. The current free public search source can rate-limit or return incomplete results. The feature branch still needs syntax/runtime tests and a live Discord test before merge/deployment.


## Combined visual intelligence (Discord image attachment)

The Worker supports an optional `/eye image:<attachment>` workflow:

1. Accept a Discord-hosted JPG, PNG, WEBP or GIF attachment, enforce an 8 MB limit, and compute a SHA-256 fingerprint.
2. If the Cloudflare Workers AI binding is configured, run a vision prompt that extracts scene description, legible text, logos/watermarks, objects, landmarks and public-place clues. It explicitly excludes facial recognition and identity inference.
3. Generate bounded public-web searches from the visible clues and return source links with a research trail.
4. Provide user-operated reverse-image search destinations (Google Lens, Bing Visual Search and TinEye). The user must upload the image to those services themselves; EYE does not silently send the photo to them.
5. Provide a Google Maps search link based on scene clues. This is a candidate lookup, not a verified geolocation.

### Limitations and privacy

- Image bytes are sent to Cloudflare Workers AI only when the `AI` binding is configured. Avoid uploading confidential or sensitive images.
- Reverse-image providers do not expose a general free API that EYE can use to search all social platforms automatically. Their public upload/search pages are offered as manual next steps.
- Public social content can be searched when indexed by the public web search provider; private posts, login-gated content and unindexed media are not accessible.
- A visual landmark suggestion or map search result is not proof of where a photo was taken.
- No face recognition, unknown-person identification, private profile discovery, GPS metadata extraction or movement tracking is performed.

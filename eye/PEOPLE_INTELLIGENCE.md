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

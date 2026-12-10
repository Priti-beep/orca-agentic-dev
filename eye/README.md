# EYE — Business Research Agent

EYE has two adapters over the project: a portable local application and an on-demand Discord integration.

## Portable USB application

See [portable quickstart](portable/README.md). Copy `portable/` to a USB drive, then launch `START_EYE_WINDOWS.bat` on Windows or `START_EYE_MAC_LINUX.sh` on macOS/Linux. Requires Python 3.10+ and internet for public research. The local dashboard binds to `127.0.0.1:8765`; research history is stored in SQLite under `portable/data/` so it travels with the USB drive.

The portable core includes public web research, source match evidence, URL deduplication foundation, local report history, local image intake, and optional OCR. No Docker or paid search API is required for this local prototype.

## Discord integration

- `/hi` — check EYE.
- `/eye query:<request>` — research a company, brand, product, market or public corporate topic.
- `/eye image:<attachment>` — investigate image provenance and public-scene clues, then cross-check public landmarks with map search links.
- The existing Cloudflare Worker is event-triggered; it does not require a continuously running Discord Gateway process or the USB drive to stay connected.
- Worker deployment instructions: [ON_DEMAND_SETUP.md](ON_DEMAND_SETUP.md) and [CLOUDFLARE_DEPLOYMENT.md](CLOUDFLARE_DEPLOYMENT.md).

## People intelligence

See [People Intelligence](PEOPLE_INTELLIGENCE.md) for public professional research and the local image-provenance skill. Example: `Who is [name]? Find their public professional background, portfolio and publications.` The Discord Worker now accepts image attachments in its handler. Re-register the Discord command with the optional attachment option described in [ON_DEMAND_SETUP.md](ON_DEMAND_SETUP.md).

## Scope and safeguards

- Public business and public-interest research only.
- No face recognition, private-person identification or tracking, personal contact discovery, private account access, or vehicle-owner lookup.
- Image analysis uses a configured Cloudflare Workers AI vision binding when enabled; the portable build retains local OCR. Images are not sent to reverse-image providers automatically.
- Search results are untrusted evidence, not proof. EYE is not an exhaustive whole-internet search engine.
- Do not submit confidential information to public search providers.

## Portable limitations

The first portable release is a working foundation, not a finished autonomous intelligence suite. The Discord Worker remains a separate adapter at this stage; shared cloud/local report synchronization and unified agent orchestration are planned follow-on work.

# Elite: Dangerous Colonisation Assistant, Backend Architecture

This document focuses on the **Python backend** of the Elite: Dangerous Colonisation Assistant: how it ingests Elite journals, stores colonisation data and exposes APIs. It is a backend‑only slice of the full architecture described in [`ARCHITECTURE.md`](ARCHITECTURE.md:1).

---

## 1. Backend technology stack

- **Framework**: FastAPI + Uvicorn (usually run as `uvicorn backend.src.main:app`)
- **Language/runtime**: Python 3.11+ (`requires-python` in
  [`backend/pyproject.toml`](backend/pyproject.toml:1); the Windows release is
  built on 3.13)
- **Config & settings**:
  - Pydantic v2 + `pydantic-settings` in [`backend/src/config.py`](backend/src/config.py:1)
  - YAML configuration in [`backend/config.yaml`](backend/config.yaml:1)
  - Inara credentials and preferences in `backend/commander.yaml` (user-created from the example)
- **Persistence**: SQLite via `sqlite3` in [`ColonisationRepository`](backend/src/repositories/colonisation_repository.py:86)
- **File watching**: `watchdog` in [`FileWatcher`](backend/src/services/file_watcher.py:1)
- **HTTP client**: the standard library's `urllib.request`, for one call only. [`github_release_source.py`](backend/src/services/github_release_source.py:1) asks the public GitHub releases API what the latest version is; nothing else under `backend/src` performs an outbound request and the Inara path (section 7) is dormant. `httpx` is a dependency of both the runtime and the dev requirements (the ASGI test client uses it), deliberately not used for the update check: the standard library already does one GET, so the shipped runtime carries no import for it.
- **Live updates**: AJAX long-polling via [`backend/src/api/changes.py`](backend/src/api/changes.py:1) backed by [`ChangeBus`](backend/src/services/change_bus.py:1)
- **Logging**: Standard library logging configured in [`backend/src/utils/logger.py`](backend/src/utils/logger.py:1)
- **Tests**: `pytest` + plugins under [`backend/tests/unit`](backend/tests/unit:1)

---

## 2. Backend project structure

```text
backend/
├── config.yaml                        # Main runtime configuration
├── example.commander.yaml             # Example per‑commander/Inara config
├── requirements.txt                   # Runtime dependencies
├── requirements-dev.txt               # Dev/test tooling
├── pyproject.toml                     # Black/isort and tooling configuration
├── src/
│   ├── __init__.py                    # Package root, defines __version__
│   ├── main.py                        # FastAPI app, lifespan, entrypoint
│   ├── runtime_entry.py               # Packaged runtime entrypoint
│   ├── launcher.py                    # Dev launcher entrypoint
│   ├── tray_app.py                    # Dev tray entrypoint
│   ├── config.py                      # Pydantic settings and config loader
│   ├── constants.py                   # Defaults shared across the backend
│   ├── api/
│   │   ├── __init__.py
│   │   ├── routes.py                  # Core REST API under /api
│   │   ├── health.py                  # /api/health, including startup progress
│   │   ├── changes.py                 # /api/changes/longpoll endpoint (AJAX live updates)
│   │   ├── settings.py                # /api/settings endpoints
│   │   ├── carriers.py                # /api/carriers endpoints (Fleet carriers)
│   │   ├── logistics.py               # /api/system/logistics (need against carrier stock)
│   │   ├── architects.py              # /api/system/architect (read and record, per system)
│   │   └── journal.py                 # /api/journal/status, etc.
│   ├── models/
│   │   ├── __init__.py
│   │   ├── api_models.py              # Response models for REST
│   │   ├── colonisation.py            # Core colonisation domain models
│   │   ├── carriers.py                # Fleet carrier domain models
│   │   ├── carrier_status.py          # Fuel, finance, crew and balance history
│   │   ├── commodity_key.py           # The one commodity key everything joins on
│   │   ├── logistics.py               # Need, carrier stock, capacity and delivery rate
│   │   ├── journal_events.py          # Typed journal event models
│   │   └── update_info.py             # Release, asset and update-status values
│   ├── repositories/
│   │   ├── __init__.py
│   │   ├── colonisation_repository.py # SQLite-backed repository
│   │   ├── colonisation_db.py        # DB location, schema version, connections
│   │   └── colonisation_mapping.py   # Stored row back into a ConstructionSite
│   ├── runtime/
│   │   ├── __init__.py
│   │   ├── app_runtime.py             # Packaged runtime orchestration
│   │   ├── backend_server.py          # In-process uvicorn control and readiness
│   │   ├── tray_ui.py                 # Packaged-runtime system tray UI
│   │   ├── tray_fallback.py           # Stand-in window when there is no tray
│   │   ├── app_singleton.py           # ApplicationInstanceLock
│   │   ├── common.py                  # Shared runtime helpers
│   │   ├── environment.py             # Runtime environment detection
│   │   ├── launcher_components.py     # Dev launcher orchestration and steps
│   │   ├── launcher_view.py           # LaunchView interface and Qt window
│   │   ├── dialogs.py                 # Showing a dialog with no window to show it over
│   │   ├── splash.py                  # Packaged-runtime startup splash window
│   │   ├── startup_monitor.py         # Readiness polling and its status line
│   │   ├── startup_report.py          # Startup progress read back off /api/health
│   │   ├── help_menu.py               # About and Check for Updates, shared
│   │   ├── update_check.py            # The tray's check: triggers, thread, prompts
│   │   └── tray_components.py         # Dev tray helpers
│   ├── services/
│   │   ├── __init__.py
│   │   ├── journal_parser.py          # Relevance, file walk and line dispatch
│   │   ├── colonisation_event_parser.py # The two events whose format changed
│   │   ├── carrier_event_parser.py    # The five fleet carrier events
│   │   ├── commander_event_parser.py  # Location, FSDJump, Docked, Undocked, Commander, LoadGame, Loadout
│   │   ├── market_event_parser.py     # MarketBuy and MarketSell, one parser
│   │   ├── journal_fields.py          # Field rules several parsers share
│   │   ├── startup_ingestion.py       # First-run backfill and repeat-run tail sync
│   │   ├── startup_progress.py        # How far that backfill has got, for the splash
│   │   ├── change_bus.py              # In-process change sequence behind the long-poll
│   │   ├── journal_ingestion.py       # Watchdog boundary; routes parsed events
│   │   ├── journal_tail_reader.py     # Incremental byte-offset reads of a journal
│   │   ├── colonisation_projection.py # Colonisation events into the repository
│   │   ├── carrier_service.py         # Carrier response builders (public surface)
│   │   ├── carrier_events.py          # Latest-event lookups over a journal stream
│   │   ├── carrier_fleet.py           # Own and squadron carriers
│   │   ├── carrier_hold.py            # Per-commodity hold from the export plus trades
│   │   ├── carrier_identity.py        # Docked + CarrierStats + CarrierLocation -> identity
│   │   ├── carrier_market.py          # Market.json merge and SpaceUsage arithmetic
│   │   ├── carrier_naming.py          # Commodity display names for the carrier views
│   │   ├── carrier_orders.py          # Cargo, buy and sell orders
│   │   ├── carrier_status.py          # Fuel, jump range, finances and crew
│   │   ├── carrier_balance.py         # Balance movements over the observed window
│   │   ├── carrier_transit.py         # Booked jump, arrival and cancellation
│   │   ├── market_export_service.py   # Reading the carrier's Market.json export
│   │   ├── logistics.py               # A system's need against carrier stock, trips and rate
│   │   ├── file_watcher.py            # Watchdog integration and event pipeline
│   │   ├── file_watcher_polling.py    # Polling fallback, mixed into FileWatcher
│   │   ├── data_aggregator.py         # Aggregates per-system data, Inara merge
│   │   ├── system_tracker.py          # Tracks current system/station
│   │   ├── release_source.py          # Where a release is read from (the seam)
│   │   ├── github_release_source.py   # The one outbound call, on urllib
│   │   ├── version_compare.py         # Dotted-integer comparison that never guesses
│   │   ├── update_service.py          # Whether to mention a release; which asset
│   │   ├── update_state.py            # The skipped version, per user
│   │   ├── architect_store.py         # Each system's typed-in architect, per user
│   │   └── inara_service.py           # Thin wrapper around Inara API
│   └── utils/
│       ├── __init__.py
│       ├── journal.py                 # Journal directory detection and file helpers
│       ├── logger.py                  # Logging configuration and helpers
│       ├── ports.py                   # Probing and choosing a bindable port
│       ├── windows.py                 # Windows-only helpers
│       ├── user_data.py               # Where the app may write its own files
│       ├── atomic_file.py             # Writing a file so no half of it is left behind
│       └── runtime.py                 # Mode, sandbox and packaged detection
└── tests/
    ├── unit/                          # Unit and integration-style tests
    └── conftest.py                    # Shared pytest fixtures
```

---

## 3. Application lifecycle and first‑run behaviour

The main FastAPI application lives in [`backend/src/main.py`](backend/src/main.py:1).

### 3.1 Startup sequence

On startup, the lifespan context manager `lifespan(app)`:

1. Loads configuration via [`get_config()`](backend/src/config.py:1).
2. Constructs core components:

   - [`ColonisationRepository`](backend/src/repositories/colonisation_repository.py:86)
   - [`DataAggregator`](backend/src/services/data_aggregator.py:36)
   - [`SystemTracker`](backend/src/services/system_tracker.py:1)
   - [`JournalParser`](backend/src/services/journal_parser.py:86)
   - [`FileWatcher`](backend/src/services/file_watcher.py:44)
   - [`SystemArchitectStore`](backend/src/services/architect_store.py:1), over
     `system-architects.json` in the per-user directory (see 8 below)

3. Stores them on `app.state` and wires dependencies:

   - [`set_dependencies`](backend/src/api/routes.py:32) for REST routes.

4. Decides whether this is a first run by reading [`repository.get_stats()`](backend/src/repositories/colonisation_repository.py:185) once (`total_sites == 0`), then **schedules the initial journal ingestion as a background task** (`_startup_ingestion` via `asyncio.create_task`) rather than awaiting it inline.

   This is a deliberate readiness guarantee. ASGI lifespan startup runs **before** uvicorn begins serving requests, so any blocking work here delays `/api/health` and freezes the packaged runtime's startup splash. Walking the full journal history can take minutes on a large journal folder, so it must never sit on the readiness path. The background task:

   - **First run (empty DB):** [`prime_colonisation_database_if_empty`](backend/src/services/startup_ingestion.py:1) walks all `Journal.*.log` files via [`JournalFileHandler._process_file`](backend/src/services/journal_ingestion.py:153) to backfill history once. It runs while the UI is already available; the change‑bus bump on completion drives the long‑poll UI to refetch and populate progressively.
   - **Repeat run (persisted DB in the per-user data directory):** only a bounded tail sync ([`sync_latest_journals_best_effort`](backend/src/services/startup_ingestion.py:1), newest few files). The full history is already persisted; live changes are handled by watchdog (plus the polling fallback when `is_packaged()` holds), so re‑scanning everything on every launch is unnecessary.

5. Configures the `FileWatcher`:

   - Calls `file_watcher.set_update_callback(...)` so that changes bump the in-process change sequence used by AJAX long-polling (`/api/changes/longpoll`).
   - Starts watching with `file_watcher.start_watching(journal_dir, process_existing=False)`. The `process_existing=False` flag skips the watcher's own blocking full‑history scan (that initial catch‑up is owned by the background task above); watchdog still delivers live updates, joined by the 0.25 s polling fallback in [`file_watcher_polling.py`](backend/src/services/file_watcher_polling.py:1) only when `is_packaged()` holds, which every shipped build does: the installed Windows build and the Flatpak both run a plain interpreter rather than a frozen executable, so the gate is the packaged layout rather than `is_frozen()` (`test_polling_fallback_runtimes.py`). Errors are handled non‑fatally so the API starts even if watching fails. That same handling hides a watchdog that cannot start at all (watchdog 3.0.0 raised `TypeError` from `Observer().start()` on Python 3.13 while every test still passed), so [`test_file_watcher_real_observer.py`](backend/tests/unit/test_file_watcher_real_observer.py) starts a real Observer on a temporary directory with the poller held off and fails unless a journal append reaches the handler through watchdog alone.

On shutdown, the lifespan handler stops the `FileWatcher` and its watchdog observer via `file_watcher.stop_watching()`.

Because the heavy ingestion is off the readiness path, `test_lifespan_readiness.py` guards that entering the lifespan returns promptly while the import completes in the background.

### 3.2 Automatic DB reset for new installs

Everything in this section lives in [`colonisation_db.py`](backend/src/repositories/colonisation_db.py:1). It runs once, at repository construction, before any query and outside the repository lock, which is what lets it sit in a module of its own.

The colonisation SQLite DB is located via [`resolve_db_file()`](backend/src/repositories/colonisation_db.py:53), which chooses:

- **Dev mode** (a source checkout): `backend/src/colonisation.db`, derived from that module's own location
- **Packaged runtime** (an installed Windows deployment or a Flatpak): the per-user data
  directory that [`user_data.py`](backend/src/utils/user_data.py:1) reports.
  `%LOCALAPPDATA%\EDColonisationAsst\colonisation.db` on Windows;
  `$XDG_DATA_HOME/EDColonisationAsst/colonisation.db` elsewhere, falling
  back to `~/.local/share`. Inside a Flatpak the sandbox points
  `XDG_DATA_HOME` at its own writable directory, so no sandbox-specific
  branch is needed. The predicate is `is_packaged()` rather than `is_frozen()`.
  Neither packaged case is frozen any more: a Flatpak never was; an
  installed Windows deployment is now a plain interpreter over readable
  sources. Both have a fixed layout they must not write into, which is the
  distinction that actually matters.

To ensure **new installs** and incompatible schema changes start from a clean slate, [`ColonisationDatabase`](backend/src/repositories/colonisation_db.py:81):

- Defines a schema version constant:

  ```python
  CURRENT_DB_SCHEMA_VERSION = 1
  ```

- Creates two tables in `_create_tables`:

  ```sql
  CREATE TABLE IF NOT EXISTS construction_sites (...);
  CREATE TABLE IF NOT EXISTS metadata (
      key   TEXT PRIMARY KEY,
      value TEXT NOT NULL
  );
  ```

- Is asked by the repository's constructor for `initialise()`:

  1. If the DB file **does not exist**:
     - Creates tables and stamps the current schema version in `metadata`.
  2. If the DB file **exists**:
     - Reads `db_schema_version` from `metadata` using `read_schema_version()`.
     - If the stored version equals `CURRENT_DB_SCHEMA_VERSION`, it is left as‑is.
     - If the version is missing or different (e.g. from an older install or a manually copied DB), it:
       - Deletes the DB file once.
       - Recreates tables.
       - Stamps the new version.

With this design:

- A **fresh install** (or a code upgrade that introduces version metadata) will automatically discard any old DB state and rebuild from journals using the first‑run import described above.
- Subsequent runs leave the DB intact and rely purely on the `FileWatcher` for incremental updates.

### 3.3 Finding the journal directory

The tracked [`backend/config.yaml`](backend/config.yaml:1) names no journal
directory; that absence is the design rather than an omission. The file is
tracked, so a path written into it is one machine's path shipped to everyone;
the one that used to be there pointed at a Linux Steam Proton prefix.

[`_default_journal_directory()`](backend/src/config.py:18) calls
[`find_journal_directory()`](backend/src/utils/journal.py:119), which probes the
usual Saved Games locations and the Steam/Proton prefixes. Setting the key in
the YAML or the journal directory in the Settings page overrides the probe.

Every view reads the same answer.
[`get_journal_directory()`](backend/src/utils/journal.py:139) returns the
configured directory (whose default is the probe's result) and is what the
commander header and the carrier endpoints use, beside the watcher, health and
reload, which read the configuration directly. It used to re-run the probe, so
a user with a folder set in Settings saw sites from that folder and the header
and carriers from another. A configured folder that does not exist is reported
rather than swapped for the detected one.

The import is deliberately **late**, inside the function rather than at module
level: `utils/__init__` imports the logger, the logger imports config, so a
top-level import here is circular.

### 3.4 Saying how far startup has got

[`startup_progress.py`](backend/src/services/startup_progress.py:1) records the
stage of the first-run backfill and how much of it is done;
[`api/health.py`](backend/src/api/health.py:1) publishes it on the health
response. The packaged runtime's splash polls health anyway, so this rides along
on a request it was already making rather than adding an endpoint of its own.

---

## 4. Data model overview

Core colonisation models live in [`backend/src/models/colonisation.py`](backend/src/models/colonisation.py:1):

- **`Commodity`**
  - `name`, `name_localised`
  - `required_amount`, `provided_amount`, `payment`
  - Derived fields:
    - `remaining_amount`
    - `progress_percentage`
    - `status` (`NOT_STARTED`, `IN_PROGRESS`, `COMPLETED`)

- **`ConstructionSite`**
  - `market_id`
  - `station_name`, `station_type`
  - `system_name`, `system_address`
  - `construction_progress`
  - `construction_complete`, `construction_failed`
  - `commodities: list[Commodity]`
  - `last_updated`, `last_source`

  Notes:
  - `construction_progress` reflects the journal field `ConstructionProgress` when present.
  - The **frontend UI does not rely on `construction_progress` for the per-site progress bar**; instead it computes a live per-site delivery percentage from commodity totals (sum provided / sum required) to avoid a “stuck” indicator when deliveries are happening.

- **`SystemColonisationData`**
  - `system_name`
  - `construction_sites: list[ConstructionSite]`
  - Computed:
    - `total_sites`, `completed_sites`, `in_progress_sites`
    - `completion_percentage`

- **`CommodityAggregate`**
  - `commodity_name`, `commodity_name_localised`
  - `total_required`, `total_provided`, `total_remaining`
  - `sites_requiring`
  - `average_payment`
  - `progress_percentage`

Journal event models are in [`backend/src/models/journal_events.py`](backend/src/models/journal_events.py:1), including:

- `ColonisationConstructionDepotEvent`
- `ColonisationContributionEvent`
- `LocationEvent`
- `FSDJumpEvent`
- `DockedEvent`
- `UndockedEvent`
- `CommanderEvent`
- `LoadGameEvent` (the credit balance the session loaded with)
- `LoadoutEvent` (the current ship and its cargo capacity)
- `MarketTransactionEvent` (both `MarketBuy` and `MarketSell`, direction carried as a flag)
- Fleet carrier events:
  - `CarrierLocationEvent`
  - `CarrierStatsEvent`
  - `CarrierTradeOrderEvent`
  - `CarrierJumpRequestEvent`
  - `CarrierJumpCancelledEvent`

Fleet carrier domain models are in [`backend/src/models/carriers.py`](backend/src/models/carriers.py:1):

- `CarrierState` is the whole snapshot: identity, hold, orders, capacity, status,
  balance history and `snapshot_time`.
- `CarrierState.space_usage` (type: `CarrierSpaceUsage`) exposes the raw `CarrierStats.SpaceUsage` breakdown when available:
  - `total_capacity`, `crew`, `module_packs`, `cargo`, `cargo_space_reserved`, `free_space`
- `CarrierState.commander_aboard` says whether the commander is on the carrier.
  It is a fact about the commander, deliberately separate from every field that
  describes the carrier, because where they are standing does not change what
  the carrier holds.
- `CarrierIdentity.transit` (type: `CarrierTransit`) carries the movement state.
  `CarrierTransitState` has two members and not three: a carrier is `PARKED` or
  `IN_TRANSIT`; a cancelled jump simply returns it to `PARKED`.

The status side lives in [`backend/src/models/carrier_status.py`](backend/src/models/carrier_status.py:1):

- **`CarrierStatus`**: `fuel_level`, `jump_range_current`, `jump_range_max`,
  `pending_decommission`, a `CarrierFinance` and a list of `CarrierCrewMember`.
- **`CarrierFinance`**: `carrier_balance`, `reserve_balance`, `available_balance`,
  `reserve_percent` and the three service tax rates.
- **`CarrierCrewMember`**: the service `role`, whether it is `activated` and
  whether it is `enabled`, plus the crew member's `name` when the journal names one.
- **`CarrierBalanceHistory`**: the `entries`, the `observed_from`/`observed_to`
  window they were seen over, the `net_change` and the number of `movements`.
  Every field is optional or empty rather than zero-filled, because a reading
  the journal did not carry is omitted rather than invented.

---

## 5. Repository and persistence

[`ColonisationRepository`](backend/src/repositories/colonisation_repository.py:86) abstracts the SQLite DB for colonisation data. It owns the queries and the locking; the file location and schema live in [`colonisation_db.py`](backend/src/repositories/colonisation_db.py:1) and the row-to-model translation in [`colonisation_mapping.py`](backend/src/repositories/colonisation_mapping.py:1).

- Table `construction_sites` holds a row per depot, with `commodities` stored as JSON.
- Table `metadata` stores `db_schema_version` and future metadata keys.

Key methods:

- `add_construction_site(site: ConstructionSite) -> None`
  - Performs `INSERT OR REPLACE` by `market_id`.
  - Serialises each `Commodity` via `model_dump()`.

- `get_site_by_market_id(market_id: int) -> Optional[ConstructionSite]`

- `get_sites_by_system(system_name: str) -> list[ConstructionSite]`

- `get_all_systems() -> list[str]`
  - Distinct `system_name` values.

- `get_all_sites() -> list[ConstructionSite]`

- `get_stats() -> dict[str, int]`
  - Computes `total_systems`, `total_sites`, `in_progress_sites`, `completed_sites` in memory.

- `update_commodity(market_id: int, commodity_name: str, provided_amount: int) -> None`
  - Loads the site.
  - Normalises `commodity_name` and each `commodity.name` via `commodity_key(...)` from [`models/commodity_key.py`](backend/src/models/commodity_key.py:1), the one key colonisation and carrier data are joined on.
  - Updates `commodity.provided_amount` using `max(old, new)`.

- `clear_all() -> None`
  - Deletes all rows from `construction_sites` (used by tests and `/api/debug/reload-journals`).

Concurrency, which the split deliberately left where it was:

- A non‑reentrant `asyncio.Lock` (`self._lock`) guards every method that opens a connection.
- A method that calls one of those must therefore NOT take the lock as well. `get_stats` and `update_commodity` are the two composed of the others, so neither takes it.
- Each connection is opened inside its own `with` block, so one transaction never spans two methods. `update_commodity` is a read and a write in two separate transactions rather than one; that is the price of the deadlock rule above and is recorded on the method.

---

## 6. Journal ingestion pipeline

### 6.1 Parser

[`JournalParser`](backend/src/services/journal_parser.py:86) owns which events matter, how a file is walked and how a line is dispatched. The per-event parsing lives in three modules beside it, grouped by how much work each group does.

- `parse_file(path) -> list[JournalEvent]`:
  - Iterates lines in `Journal.*.log` and calls `parse_line()`.
  - One unreadable line is logged and skipped; one unreadable file yields an empty list. Neither abandons the rest.
  - Decodes with replacement, so a byte that is not UTF-8 costs the line it is on rather than every event in the file.

- `parse_line(line: str) -> Optional[JournalEvent]`:
  - Parses JSON and reads the timestamp.
  - Filters to `RELEVANT_EVENTS`, then looks the event up in `_EVENT_PARSERS` and calls it. The table replaced an if/elif chain that restated every event name a second time.
  - `RELEVANT_EVENTS` stays a separate `ClassVar` because it is a subclass extension point; a subclass that widens it past what the table knows gets `None` rather than an exception.

The sixteen events, by module:

| Module | Events | Why they are together |
|---|---|---|
| [`colonisation_event_parser.py`](backend/src/services/colonisation_event_parser.py:1) | `ColonisationConstructionDepot`, `ColonisationContribution` | The only two whose journal format has changed in service, so the only two carrying real normalisation |
| [`carrier_event_parser.py`](backend/src/services/carrier_event_parser.py:1) | `CarrierLocation`, `CarrierStats`, `CarrierTradeOrder`, `CarrierJumpRequest`, `CarrierJumpCancelled` | The fleet carrier feature area, reconciled downstream by `carrier_identity`, `carrier_orders`, `carrier_status` and `carrier_transit` |
| [`commander_event_parser.py`](backend/src/services/commander_event_parser.py:1) | `Location`, `FSDJump`, `Docked`, `Undocked`, `Commander`, `LoadGame`, `Loadout` | Where the commander is, who they are, what they are worth as the session opens and what their ship can carry; all seven are plain field maps. `Undocked` matters as much as `Docked`: without it, a docking stays true forever |
| [`market_event_parser.py`](backend/src/services/market_event_parser.py:1) | `MarketBuy`, `MarketSell` | One parser for both, because they are the same shape. Direction is carried as a flag so the hold derivation never has to know journal spellings |

`parse_construction_depot` normalises:

  - Old `Commodities` arrays with `Total`/`Delivered`.
  - New `ResourcesRequired` arrays with `RequiredAmount`/`ProvidedAmount`.
  - Missing station and system fields, which are left empty rather than raising. Current journals omit both, so naming the site is the projector's job (section 6.2); a placeholder written here would read to it as a real name and file every site under one "Unknown System".

A station name that is a localisation key (`$EXT_PANEL_ColonisationShip; ...`) is read as its `StationName_Localised` by [`journal_fields.py`](backend/src/services/journal_fields.py:1), which the depot, `Location`, `Docked` and `Undocked` parsers share. Any other name is kept exactly as written, because a fleet carrier's `StationName` is the callsign the carrier matching compares against.

`parse_contribution` supports both:

  - Legacy flat schema (`Commodity`, `TotalQuantity`).
  - New `ColonisationContribution` with `Contributions: [{Name, Name_Localised, Amount}]`. Every item becomes a `ContributionItem` on the event's `items`; the projector records each one. This shape states no cumulative total, so each delivery's amount stands in as a lower bound. The repository keeps the larger of that and what it holds; the next depot snapshot carries the real total. Summing deliveries would double-count whenever a journal is re-read.
  - Anything else raises `ValueError`, which `parse_line` turns into a warning and a `None`.

### 6.2 Ingestion and system tracking

Ingestion is three collaborators, split so that the watchdog boundary, the reading of a file being written and the repository merge rules are each testable on their own.

[`JournalFileHandler`](backend/src/services/journal_ingestion.py:62) is the watchdog boundary and the router:

- Hooks into `watchdog` events:

  - `on_created`, `on_modified` schedule `_process_file(path)` on the event loop for any `Journal.*.log`.
  - `on_modified` also fires the `__exports__` refresh for the companion exports (`Market.json`, `Cargo.json`, `Status.json`), which are never parsed here.

- `_process_file(file_path: Path) -> None`:

  1. Asks [`JournalTailReader`](backend/src/services/journal_tail_reader.py:38) for the events appended since the last pass.
  2. Routes each one through `_route_event`, updating [`SystemTracker`](backend/src/services/system_tracker.py:1) for:
     - `LocationEvent`
     - `FSDJumpEvent`
     - `DockedEvent`
  3. Hands every colonisation event to [`ColonisationProjector`](backend/src/services/colonisation_projection.py:40).
  4. Tracks which systems were updated and invokes the optional `update_callback(system_name)`; in production this bumps the in-process change sequence used by AJAX long-polling.
  5. Records best-effort diagnostics through `_record_diagnostics`, the single guarded write behind `/api/watcher/status`. A failure there never interrupts ingestion.

[`JournalTailReader`](backend/src/services/journal_tail_reader.py:38) keeps a byte offset and a partial-line buffer per file, so every pass, the first sight of a file included (from offset zero), reads only what lies past the offset and advances it by exactly the bytes it read. The first sight used to be a whole-file parse that skipped whatever the game appended during it, dropped a half-written last line and lost the whole file to one bad byte. A read that fails consumes nothing and is retried on the next pass. A partial final line (the game mid-write) is retained and retried rather than parsed as truncated JSON; a file that has shrunk has been rotated, so its state is discarded and the file re-read.

[`ColonisationProjector`](backend/src/services/colonisation_projection.py:40) owns the repository writes:

- `project_docked` creates a placeholder `ConstructionSite` or upgrades an existing one's metadata, which is what reflects a renamed site.
- `project_depot` converts raw commodity payloads into `Commodity` models and merges the snapshot with any existing site, ensuring progress values never regress: commodity amounts and overall progress take the larger value; completion and failure stay reported once reported, because journal files are taken in modification order and a stale snapshot can be projected last. A commodity with no internal name is keyed by its localised name; one with neither is skipped rather than collapsing into a single row. Each name is taken from the first source that knows it: the stored site, then the event, then the system tracker, then a placeholder. A stored placeholder does not count as known, so a site saved as "Unknown System" takes its real system from its next snapshot. It returns the resolved system name, since depot events frequently omit `StarSystem`.
- `project_contribution` calls `repository.update_commodity`.

### 6.3 First‑run vs incremental ingestion

- **First run / empty DB:**
  - `prime_colonisation_database_if_empty(...)` runs once, in a background task scheduled during startup (see section 3.1), so it never blocks server readiness.
  - It uses `JournalFileHandler._process_file` to ingest all historical `Journal.*.log` files, bumping the change bus so the UI populates progressively.

- **Repeat launch / non-empty DB:**
  - Only a bounded tail sync (`sync_latest_journals_best_effort`) runs in the background; the persisted DB already holds prior history.
  - The watcher is started with `process_existing=False`, so no full re‑scan happens on the readiness path.

- **Normal operation:**
  - `FileWatcher` watches the journal directory and calls the same `_process_file` for changed/created files.
  - Only new activity is ingested; the DB persists across restarts unless a schema reset is triggered by `ColonisationRepository`.

---

## 7. Aggregation and Inara integration

> **The Inara branch is inert in the shipped build.**
> [`get_system_colonisation_data`](backend/src/services/inara_service.py:36) performs no HTTP request and returns an empty list unconditionally, so `aggregate_by_system` always takes its "no Inara data" path and returns local journal data alone. The reason is upstream: no confirmed INAPI v1 event exposes the construction and colonisation data this feature needs. An earlier attempt was built on community-goal events, which are unrelated and produced misleading errors and logs.
>
> The merge rules below therefore describe code that only test doubles reach today. They are documented because they are the contract any future Inara integration must satisfy, not because they currently run. `INARA_API_URL` and the module-level rate-limit and cache state beside it (`_MIN_CALL_INTERVAL_SECONDS`, `_CACHE_TTL`, `_last_call_at`, `_ban_until`, `_rate_limit_lock`, `_system_cache`) are likewise unreferenced, held for that same future call.
>
> EDCA makes no outbound request for colonisation data. Beyond the loopback probes it runs against itself, the only call it ever makes is the update check: one anonymous GET to the public GitHub releases API, asking what the latest published version is, carrying no identifier and no journal data. When that version is newer the user is offered the asset matching the platform they are running (falling back to the releases page), the chance to skip that version or to decide later.
>
> **There is exactly one update check in the product and it belongs to the tray.** [`update_check.py`](backend/src/runtime/update_check.py:1) fires it once per run, shortly after the tray appears, never repeating; a skipped version is remembered in [`update_state.py`](backend/src/services/update_state.py:1)'s per-user file so it is not raised again. The tray additionally offers a manual check from Help then Check for Updates, which ignores the skip and reports every outcome.
>
> The web UI has none, for one reason: it is served over the local network and designed to be read from a tablet beside the cockpit, so it cannot know whether the device reading it is the machine EDCA is installed on. Every offer it made was an offer to download a package the device might have no way to install. The tray runs on the machine that can act on the answer. Two surfaces also meant one release could raise two prompts, each with a skip the other could not see.

[`DataAggregator`](backend/src/services/data_aggregator.py:36) provides high-level views over `ConstructionSite` data:

- `aggregate_by_system(system_name) -> SystemColonisationData`:

  - Fetches local sites via `repository.get_sites_by_system(system_name)`.
  - Merges those local sites with whatever [`InaraService`](backend/src/services/inara_service.py:1) returns, which in the shipped build is always nothing (see the note above):

    - Upgrades local sites to completed when Inara marks them as complete.
    - Adds Inara‑only completed sites.
    - Never introduces “phantom” in‑progress sites from Inara.

  - Supports a preference `config.inara.prefer_local_for_commander_systems` to prefer journal data in systems the commander has visited. Like the rest of the Inara configuration it is yaml/env-only: the Settings UI and `/api/settings` do not expose it.

- `aggregate_commodities(sites) -> list[CommodityAggregate]`:

  - Re-aggregates all `Commodity` instances across sites into per‑commodity totals and averages.

- `get_system_summary(system_name) -> dict[str, Any]`:

  - Convenience helper returning counts, completion percentage and the most‑needed commodity.

These methods power:

- `GET /api/system`
- `GET /api/system/commodities`
- `GET /api/sites`
- AJAX long-poll notifications via `/api/changes/longpoll`.

---

## 8. REST and live update APIs (backend facets)

The backend’s colonisation APIs are defined in:

- [`backend/src/api/routes.py`](backend/src/api/routes.py:1)
- [`backend/src/api/journal.py`](backend/src/api/journal.py:1)
- [`backend/src/api/settings.py`](backend/src/api/settings.py:1)
- [`backend/src/api/changes.py`](backend/src/api/changes.py:1)

Fleet carrier endpoints are defined in [`backend/src/api/carriers.py`](backend/src/api/carriers.py:1) and are powered by [`backend/src/services/carrier_service.py`](backend/src/services/carrier_service.py:1).

Key carrier endpoints:

- `GET /api/carriers/current`: current docking context. Whether the commander is
  on a Fleet carrier **right now**, resolved from the newest event that settles
  it rather than from the last docking on record (see below).
- `GET /api/carriers/current/state`: reconstructed snapshot including:
  - Identity + services, plus the transit state when a jump is booked
  - Buy and sell orders from `CarrierTradeOrder` events
  - The per-commodity hold, with the age of the export it is anchored on and any tonnage it cannot account for (see below)
  - Capacity metrics from `CarrierStats.SpaceUsage`
  - `space_usage` breakdown (when present)
  - Fuel, jump range, finances, tax rates and crew
  - The balance history over the window the journal covers
  - `commander_aboard`, saying whether the commander is on it
  - Market.json merge to avoid “missing order” artefacts when the journal only emits deltas
- `GET /api/carriers/mine`: known own/squadron carriers derived from recent `CarrierStats`/`CarrierLocation`.

### 8.1 Where the commander is and where the carrier is

Two separate questions that the API used to answer as one.

**Is the commander aboard?** `find_current_carrier_docking` in
[`carrier_events.py`](backend/src/services/carrier_events.py:1) takes the newest
event that settles it (out of `Docked`, `Undocked`, `FSDJump` and `Location`)
and stops there. Its predecessor asked only when the commander was last at a
carrier, which is a question whose answer stays true forever; `Undocked` was not
parsed at all, so nothing could ever make it false again.

**Where is the carrier?** `derive_carrier_transit` in
[`carrier_transit.py`](backend/src/services/carrier_transit.py:1) reads
`CarrierJumpRequest` for a booked jump and clears it on the arriving
`CarrierLocation`. The arrival must match the destination `SystemAddress`: a
login writes a `CarrierLocation` for the carrier's *current* system, which
appears in real journals and would otherwise clear a live transit.
`CarrierJump` is not used, because it carries no `CarrierID` and is only written
when the commander is aboard, which makes it the wrong anchor.

The state endpoint answers for the carrier whether or not the commander is on
it, rebuilding from the last time they were, returning 404 only when no
carrier can be resolved from the journal window at all. Not aboard, "their
carrier" is the one the newest `CarrierStats` names (`find_own_carrier_docking`),
matched to a docking by id or callsign; it used to be the last carrier docked
at, so one visit to somebody else's carrier replaced the commander's own. Only
a journal with no `CarrierStats` at all falls back to the last carrier docked
at.

### 8.2 The carrier hold

Elite Dangerous emits no carrier inventory event, so [`carrier_hold.py`](backend/src/services/carrier_hold.py:1) derives one. Three sources, two of which produce it and one of which checks it:

- **`Market.json` `Stock` is the anchor.** It is absolute; it is also the carrier's real hold rather than only what is listed for sale. The game rewrites it when the commander docks and opens the carrier's commodity market, so it is a snapshot rather than a live reading.
- **`MarketBuy` and `MarketSell` against the carrier's own market move it afterwards.** Buying takes tonnage out; selling puts tonnage in. These are why those two events are parsed at all.
- **`CarrierStats.SpaceUsage.Cargo` is an independent total**, so the difference against the summed hold is surfaced rather than hidden. Zero means the snapshot still agrees with the carrier.

**The snapshot is the anchor, never a starting guess.** Reconstructing a hold from transactions alone was measured against 629 `CarrierStats` samples from a real carrier and matched none of them, drifting by up to 4,880 tonnes and producing impossible negatives, because cargo also moves by routes the commander's own journal never records. Every derived tonnage is therefore clamped at zero.

What the carrier **holds** and what it is **offering** are separate questions. A sell order's `Stock` is the tonnage attached to that order and stays journal-derived; the hold covers every commodity aboard whether or not it carries an order. Reading one as the other is what previously hid cargo with no sell order against it.

### 8.3 The balance history

[`carrier_balance.py`](backend/src/services/carrier_balance.py:1) reports every
movement in the carrier's balance across the journal window and attaches **no
cause to any of them**. That is deliberate and is not a gap to be filled later:
the game emits no upkeep event; nothing in the journal separates upkeep from
a tritium purchase or from trade income. Reconstructing upkeep was measured
against six months of real journals and does not work: of seventy downward
movements not one fell on a weekly cadence. So the history reports what moved
and when, saying nothing about why.

Key colonisation endpoints:

- `GET /api/health`: version, build marker, journal directory and accessibility,
  plus a `startup` block ([`StartupProgressResponse`](backend/src/models/api_models.py:61))
  carrying the stage, the files and bytes done against their totals, a percentage
  by bytes and a message. It rides on health rather than on an endpoint of its
  own because the splash already polls health to decide when to open the browser.
  Progress is measured in bytes rather than files: journal files vary hugely in
  size; counting files makes the bar lurch.
- `GET /api/journal/status`: the commander's current status, read on demand
  from the newest journal file: the current system, the commander's name
  (`Commander` event), the credit balance the session loaded with (`LoadGame`;
  the journal records no running balance, so this is the freshest reading that
  exists) and the docked context (station name and type plus `is_docked`,
  settled by the newest of `Docked`/`Undocked`/`FSDJump`/`Location`). Every
  game session opens its journal with `Commander` and `LoadGame` events, which
  is why none of this is a stored setting.
- `GET /api/systems`: systems with construction sites.
- `GET /api/systems/search?q=...`: fuzzy search over known systems.
- `GET /api/systems/current`: current system/station from `SystemTracker`.
- `GET /api/system?name=...`: `SystemColonisationData` for one system.
- `GET /api/system/commodities?name=...`: aggregated `CommodityAggregate` list.
- `GET /api/system/logistics?name=...`: the system's remaining need per
  commodity against the commander's carrier, with suggested-order inputs, trips
  left in the current ship and this session's delivery rate
  ([`api/logistics.py`](backend/src/api/logistics.py:1)). Nothing is stored:
  each request takes the sites from the aggregator, rebuilds the carrier state
  from the newest 25 journal files exactly as the carrier endpoints do and
  reads `Loadout`, `LoadGame` and `ColonisationContribution` from the same
  events. The arithmetic is pure, in
  [`services/logistics.py`](backend/src/services/logistics.py:1). A carrier
  whose hold has never been read reports its stock as unknown (null), never
  zero; its open buy orders still show. A system with no sites answers 404.
- `GET /api/system/architect?name=...` and `PUT /api/system/architect`: the
  commander recorded as a system's architect
  ([`api/architects.py`](backend/src/api/architects.py:1)). The journal names
  no architect (no location event carries one), so this is the one fact in the
  system view the commander types in. Both names arrive trimmed; a blank
  architect clears the record; a name over `ARCHITECT_NAME_MAX_LENGTH` is
  refused with 422. It is kept in `system-architects.json` beside the update
  state, never in the colonisation database: that database is derived and is
  deleted on a schema change, while a typed name cannot be rebuilt from the
  journals at all.
  A file that exists but cannot be read is never saved over; the save answers
  500 naming the file instead. A save bumps the change bus so other open
  windows refetch.
- `GET /api/sites`: global list of in‑progress and completed sites.
- `GET /api/sites/{market_id}`: detail view of a single site.
- `GET /api/stats`: high-level stats from the repository.
- `POST /api/debug/reload-journals`: explicit full re‑import using the same pipeline as the first‑run preload. It answers 404 and clears nothing when the journal folder is missing or holds no journal files; only then is the database cleared and rebuilt.

Every request passes [`request_guard.py`](backend/src/api/request_guard.py:1) first. A Host that is not an IP literal, `localhost` or this machine's own name is refused with 400, which defeats DNS rebinding while keeping tablet access by LAN address. A write (`POST`, `PUT`, `PATCH`, `DELETE`) that names an Origin other than the page's own or a configured CORS origin is refused with 403, because a bodiless cross-origin POST needs no preflight. Neither rule authenticates anyone: a LAN peer can still read and write.

Live updates:

- `GET /api/changes/longpoll?since=<seq>&timeout_s=<seconds>`
- The response is `{ "seq": <int>, "changed": <bool> }`.
- Clients long-poll in a loop; when `changed` is true they refetch the relevant REST endpoints.

---

## 9. Backend testing

Backend tests under [`backend/tests/unit`](backend/tests/unit:1) cover:

- Journal parsing: [`test_journal_parser.py`](backend/tests/unit/test_journal_parser.py:1)
- File watcher and ingestion: [`test_file_watcher.py`](backend/tests/unit/test_file_watcher.py:1)
- Aggregation and Inara integration: [`test_data_aggregator.py`](backend/tests/unit/test_data_aggregator.py:1)
- Repository behaviour and commodity updates: [`test_repository.py`](backend/tests/unit/test_repository.py:1)
- System tracker and journal utilities: [`test_system_tracker_and_utils.py`](backend/tests/unit/test_system_tracker_and_utils.py:1)
- API routes: [`test_api_routes.py`](backend/tests/unit/test_api_routes.py:1), [`test_api_journal_and_settings.py`](backend/tests/unit/test_api_journal_and_settings.py:1)
- Fleet carrier behaviour, one suite per question rather than one per module:
  [`test_carrier_docking.py`](backend/tests/unit/test_carrier_docking.py:1) (is the
  commander aboard), [`test_carrier_transit.py`](backend/tests/unit/test_carrier_transit.py:1)
  (booked, arrived, cancelled), [`test_carrier_hold.py`](backend/tests/unit/test_carrier_hold.py:1),
  [`test_carrier_status.py`](backend/tests/unit/test_carrier_status.py:1) and
  [`test_carrier_balance.py`](backend/tests/unit/test_carrier_balance.py:1)
- Colonisation logistics: [`test_commodity_key.py`](backend/tests/unit/test_commodity_key.py:1)
  (one key for every spelling), [`test_logistics.py`](backend/tests/unit/test_logistics.py:1)
  (need against carrier stock, open orders, a carrier or hold that is unknown),
  [`test_logistics_session.py`](backend/tests/unit/test_logistics_session.py:1)
  (cargo capacity, trips, the session's contributions and the delivery rate) and
  [`test_api_logistics.py`](backend/tests/unit/test_api_logistics.py:1)
- System architects: [`test_architect_store.py`](backend/tests/unit/test_architect_store.py:1)
  (absence, persistence, clearing, a damaged file never saved over, a failed
  write reported) and [`test_api_architects.py`](backend/tests/unit/test_api_architects.py:1)
- Startup: [`test_startup_ingestion.py`](backend/tests/unit/test_startup_ingestion.py:1),
  [`test_startup_progress.py`](backend/tests/unit/test_startup_progress.py:1),
  [`test_lifespan_readiness.py`](backend/tests/unit/test_lifespan_readiness.py:1)
- Port selection: [`test_ports.py`](backend/tests/unit/test_ports.py:1)
- The update check, one suite per question rather than one per module:
  [`test_version_compare.py`](backend/tests/unit/test_version_compare.py:1)
  (what counts as newer; what is not a version at all),
  [`test_update_service.py`](backend/tests/unit/test_update_service.py:1)
  (what to report; which asset),
  [`test_github_release_source.py`](backend/tests/unit/test_github_release_source.py:1)
  (the request it sends and every unusable payload, through an injected
  opener so no test reaches the network) and
  [`test_update_state.py`](backend/tests/unit/test_update_state.py:1)
  (remembering a skip; surviving every way that can fail)
- Live update long-poll is exercised indirectly via API wiring tests and frontend integration.
- Runtime/launcher/tray stack: [`test_runtime_components.py`](backend/tests/unit/test_runtime_components.py:1), [`test_runtime_entry.py`](backend/tests/unit/test_runtime_entry.py:1), [`test_launcher.py`](backend/tests/unit/test_launcher.py:1), [`test_tray_app.py`](backend/tests/unit/test_tray_app.py:1), [`test_update_check_after_close.py`](backend/tests/unit/test_update_check_after_close.py:1) (an update check whose controller is deleted mid-request)

The first‑run preload logic and DB versioning are exercised indirectly via:

- Repository tests (schema creation and data round‑trip).
- API reload tests (`test_reload_journals_processes_journal_files`).
- File watcher integration tests for depot + contribution flows, including the new `ColonisationContribution` array schema.

The suite runs with branch coverage and a hard 100% gate on the testable
backend surface. `python -m pytest -q` from the repository root is the
invocation to use: it runs this suite together with the setup program's under
one gate. A whole-suite run from `backend/` does not currently get past
collection (see [`TESTING.md`](TESTING.md)). See it also for the gate scope, the omit
rationale for the Qt runtime shell and the no-mock-libraries testing
conventions.

This document should give you a concise, backend‑only view of how EDCA ingests journals, stores colonisation state and surfaces it via APIs, including the **automatic DB reset and first‑run journal import** that a new install goes through.

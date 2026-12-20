# Elite: Dangerous Colonisation Assistant, Architecture Overview

This document is the **front door** to the EDCA architecture. It gives you the big picture and points you to the detailed backend and frontend/runtime documents that now serve as the source of truth.

---

## 1. High-level system overview

```text
┌─────────────────────────────────────────────────────────────────────┐
│                          React Frontend (Vite)                     │
│  - System selector, site list, Fleet Carriers, settings UI         │
│  - Talks to backend via:                                           │
│      • REST  → http://localhost:47021/api/*                         │
│      • Live updates (AJAX long-poll) → http://localhost:47021/api/changes/longpoll │
└─────────────────────────────────────────────────────────────────────┘
                            ▲                  ▲
                            │                  │
                   JSON over HTTP     JSON over HTTP
                        (REST)           (long-poll)
                            │                  │
                            ▼                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    Python Backend (FastAPI)                         │
│                                                                     │
│  - Journal ingestion pipeline                                       │
│      • Watches Elite journals via watchdog                          │
│      • Parses relevant events                                       │
│      • Updates SQLite-backed repository                             │
│  - Aggregation services                                             │
│      • Aggregates data per system/site                              │
│      • Carries a dormant Inara hook that makes no request           │
│  - APIs                                                             │
│      • REST routes under /api/*                                     │
│      • Live updates via AJAX long-poll (/api/changes/longpoll)       │
│      • Fleet carrier endpoints under /api/carriers/*                │
└─────────────────────────────────────────────────────────────────────┘
                            ▲
                            │  filesystem (journal directory)
                            │
┌─────────────────────────────────────────────────────────────────────┐
│                 Elite: Dangerous Journal Files                      │
│  - Journal.*.log  (line-delimited JSON events)                      │
│  - Location/FSDJump/Docked/Undocked/Commander track context         │
│  - Colonisation* events expose construction depot state             │
│  - Carrier* events expose carrier state, movement and finances      │
└─────────────────────────────────────────────────────────────────────┘
```

At a glance:

- The **backend** watches and parses Elite: Dangerous journal files, persists colonisation state in SQLite, reconstructs Fleet carrier state in memory and exposes REST APIs plus an AJAX long-poll live update endpoint.
- The **frontend** is a React/TypeScript app (MUI, Zustand, Vite) that consumes those APIs to show system progress, shopping lists, the carrier's stock against what the sites need, trips left, the session's delivery rate, alerts, carrier state and settings.

- A **runtime layer** (Qt launcher, tray, the installed deployment) wraps the backend and serves the built frontend to end users, enforcing a single-instance guarantee per OS user.

---

## 2. Detailed architecture documents

For implementation-level detail, use the split architecture docs at the project root:

### 2.1 Backend architecture

See [`ARCHITECTURE_1_backend.md`](ARCHITECTURE_1_backend.md:1).

That document focuses on:

- FastAPI app structure and lifespan.
- Journal ingestion:
  - Parser, file watcher, system tracker.
  - First-run import vs incremental updates.
- Colonisation data model and SQLite repository:
  - `ConstructionSite`, `Commodity`, `SystemColonisationData`, `CommodityAggregate`.
  - DB schema, versioning and automatic reset for incompatible schema changes.
- Fleet carrier state reconstruction from carrier journal events:
  - `CarrierLocation`, `CarrierStats`, `CarrierTradeOrder`.
  - `Market.json` snapshot merge to avoid missing orders when only deltas are emitted.
  - The per-commodity hold, anchored on that export and carried forward by the
    commander's own `MarketBuy`/`MarketSell` against the carrier.
  - Fuel, jump range, finances, tax rates, crew and the balance history, all
    from `CarrierStats`.
  - Movement, from `CarrierJumpRequest`, `CarrierJumpCancelled` and the
    arriving `CarrierLocation`.
  - Whether the commander is aboard, resolved from the newest of
    `Docked`/`Undocked`/`FSDJump`/`Location` rather than from the last docking
    seen, which stays true forever.
  - Commodity display names for the carrier views.
- One commodity key, in `models/commodity_key.py`, that colonisation and
  carrier data are joined on.
- Colonisation logistics, computed per request from the newest journal files
  and nothing stored: each commodity's remaining need in a system against the
  carrier's stock, the current ship's cargo capacity and the session's
  contributions.
- Each system's architect, the one colonisation fact the commander types in,
  kept in a per-user file rather than the derived database.
- Data aggregation and the dormant Inara integration (no request is made).
- Backend REST APIs and AJAX long-poll live updates.
- Startup progress reported on the health endpoint, so the splash can say how
  far the first-run journal import has got.
- Journal directory detection, so a normal installation needs no configuration.
- Backend testing and quality tooling.

### 2.2 Frontend & runtime architecture

See [`ARCHITECTURE_2_frontend_and_runtime.md`](ARCHITECTURE_2_frontend_and_runtime.md:1).

That document focuses on:

- React/TypeScript frontend:
  - Component structure (SystemSelector, the SiteList family with its
    LogisticsPanel and SystemArchitectField, the FleetCarriers family, AlertBanners, SettingsPage with
    AlertSettings, AboutPanel).
  - Stores (`colonisationStore`, `carrierStore`, `logisticsStore`).
  - Hooks for live updates, keep-awake, theme, backend metadata, the system's
    logistics, its recorded architect and alerts.
  - How the UI uses `/api/*` and AJAX long-polling at `/api/changes/longpoll`.
- Fleet Carriers UI:
  - Carrier header, services and a transit chip when a jump is booked.
  - Three sub-tabs: Market, Cargo and Status.
  - Known own/squadron carriers list.
- Settings UI:
  - Journal directory override, on top of the detected default; the one
    setting the backend keeps. Keep-awake and the alert choices are kept in
    the browser instead. The commander's name is not a setting (it is read
    from the journals) and the dormant Inara configuration is yaml/env-only.
- Runtime / launcher / tray stack:
  - `ApplicationInstanceLock` and single-instance behaviour.
  - Dev launcher window and tray controller.
  - Packaged runtime (in-process uvicorn plus Qt tray), which on Windows is a
    plain interpreter over readable sources rather than a compiled binary.
- Deployment on each platform: the installed Windows runtime, the Flatpak
  build and the run-from-source helper scripts.
- Frontend and runtime tests.

These two files are the authoritative, up-to-date references for how EDCA works internally.

### 2.3 What enforces the shape

The layering those documents describe is asserted by
[tests/structural/test_structural.py](tests/structural/test_structural.py),
which reads source files and walks their syntax trees rather than importing
anything. Before it existed the shape held by habit rather than by rule.

- **`models` is the innermost layer.** It imports nothing else from the
  backend. `test_models_import_nothing_else_from_the_backend`.
- **Nothing imports outwards.** `repositories` stays free of `api`, `services`
  and `runtime`; `services` stays free of `api` and `runtime`; `api` stays free
  of `runtime`. `IColonisationRepository` designs that seam and this guards it.
  An import deferred inside a function counts exactly as one at module level.
  Every spelling counts too: `from .. import api`, `src.` and `backend.src.`
  absolute imports and a literal `importlib.import_module` or `__import__`.
  `test_backend_layers_import_only_inwards`, with planted violations proving
  each spelling is caught in `test_every_spelling_of_an_outward_import_is_caught`.
- **The setup program is a separate program.** It imports nothing from
  `backend/`, which is what keeps its compiled onefile down to PySide6 plus the
  standard library. `test_the_setup_program_imports_nothing_from_the_application`.
- **No file exceeds 400 lines.** The rule arrived with an allowlist of the
  nineteen that were already over it, which could only shrink and which a
  staleness test emptied one entry at a time. It is empty, so the allowlist and
  that test are gone and the cap now applies to every scanned file without
  exception. `test_modules_within_line_limit`.
- **One commodity key.** Colonisation and carrier data join on the key from
  `models/commodity_key.py`; any other backend module spelling the journal's
  `_name` suffix as a constant fails
  [tests/structural/test_commodity_key_home.py](tests/structural/test_commodity_key_home.py),
  `test_the_commodity_key_is_derived_in_one_place`, with a planted second
  normaliser proving it in `test_a_planted_second_normaliser_is_caught`.

The size scan reads TypeScript as well as Python, because four of the nineteen
were front-end components. `buildexe.py` and `buildinstaller.py` are outside
every scan: they are linear recipes read top to bottom.

---

## 3. The setup program

The `installer/` package is a second, self-contained program that ships the
first one. It imports nothing from `backend/` and is deliberately
dependency-light: process detection is `tasklist`, version comparison is a
tuple compare and shortcuts are written through the Windows scripting host, so
its compiled onefile pulls in nothing beyond PySide6 and the standard library.

It follows the same shape as the application, for the same reason.

```text
installer_main.py     entry point (compiled by buildinstaller.py)
installer/
├── app.py            composition root: crash logging, command line, window
├── cli.py            --uninstall / --quiet / --help
├── constants.py      every name written to disk or to the registry
├── ops/              side effects, no Qt
│   ├── commands.py       the one seam through which the installer shells out
│   ├── copy_tree.py      the payload copy and delete, with per-file progress
│   ├── errors.py         the typed exception hierarchy
│   ├── install_ops.py    install, upgrade, reinstall, downgrade, repair
│   ├── paths.py          the per-user locations, from environment variables
│   ├── payload.py        finding the payload and what travels with it
│   ├── progress.py       the phases and their percentage spans
│   ├── running_app.py    detecting, closing and launching the application
│   ├── shortcuts.py      the Desktop and Start Menu shortcuts
│   └── uninstall_ops.py  removal, including the deferred delete
├── state/            installed state, no Qt
│   ├── model.py          the snapshot the window reads
│   ├── registry.py       the HKCU Uninstall and Run records
│   └── versioning.py     version comparison
├── shared/           resource anchoring and crash logging, no Qt
└── ui/               the only Qt client: window, dialogs, theme, worker thread
```

`ops` and `state` hold every side effect and import no Qt, which is what
allows them to sit inside the 100% coverage gate alongside the backend.

### The three seams

Three seams keep the privileged work testable:

- every external command goes through an injectable `CommandRunner`, so no
  test spawns a process it did not intend to;
- the HKCU locations are a `RegistryKeys` value rather than constants baked
  into each function, so a test writes to a scratch key instead of the user's
  own registration;
- the per-user directories come from environment variables, so the suite
  redirects the profile into a temporary tree; the payload is anchored on
  the `installer` package directory, so the suite redirects that too and
  stages a tiny tree in place of the real payload.

### Where the payload lives

The payload is a plain directory tree rather than an archive, staged by
`buildinstaller.py` under `build/payload/` and embedded by Nuitka at
`installer/payload`. It is resolved relative to the installer package, which
holds in both a source run and a compiled run, with the directory beside the
launcher kept as a further candidate so an installer built before this change
still resolves. A payload that cannot be found is a hard failure: the previous
last-resort fallback to the project root would, after the move into a
subpackage, have installed the installer's own sources.

The application is not in that payload. It travels as
`installer/runtime/edca-runtime.zip`, embedded separately, because Nuitka
strips executables and `.py` files out of an included data directory and an
unfrozen EDCA is over a thousand of them. On install the archive is extracted
into the install directory, every member resolved against the target first so
an entry that would climb out of it is refused rather than followed.

### Invariants and what enforces them

Each of these is a rule the setup program must not break, followed by the
test in [tests/installer/](tests/installer) that fails if it does.

- **The primary action is one pass.** Install, upgrade, reinstall and
  downgrade are the same sequence and the button says which one it is about
  to do. An older installation is removed and replaced without a second run.
  `test_install_is_one_pass_over_an_older_installation`,
  `test_classify_reports_upgrade_reinstall_and_downgrade`.
- **No action touches files the running application holds.** Install, repair
  and uninstall all detect a running application and offer to close it,
  stating that the running session ends; declining stops the action. The
  close is a forced termination followed by a bounded poll for the file lock
  to release, because the app minimises to the tray rather than exiting when
  its window closes.
  `test_install_refuses_while_the_app_is_running`,
  `test_repair_refuses_while_the_app_is_running`,
  `test_uninstall_closes_a_running_application_first`,
  `test_close_running_app_ends_the_process_and_waits_for_the_lock`,
  `test_close_running_app_reports_a_process_that_will_not_end`.
- **The uninstaller never deletes its own running image.** What is registered
  is a copy of the setup program under `_uninstall/` inside the install
  directory. Whatever is left after the in-place delete is handed to a
  detached PowerShell helper that polls until the lock releases, rather than
  sleeping once and hoping.
  `test_copy_uninstaller_places_a_copy_under_the_install`,
  `test_remove_install_dir_defers_when_it_holds_the_running_executable`,
  `test_the_deferred_script_polls_rather_than_waiting_once`.
- **A repair preserves the sign-in setting.** It is read back from the Run
  key rather than assumed off, so a repair reflects what is registered
  instead of writing an unticked box over the user's choice.
  `test_repair_leaves_the_sign_in_setting_exactly_as_it_was`,
  `test_autostart_can_be_enabled_then_disabled`.
- **Nothing is written outside the install directory.** Both writers are
  guarded by the same check. The payload copy resolves every destination and
  confirms it is inside the target, skipping links rather than following them;
  the runtime extraction puts every archive member through that same check, so
  an entry naming a path that climbs out of the target is refused rather than
  followed.
  `test_safe_destination_refuses_a_path_that_leaves_the_target`,
  `test_copy_tree_skips_a_linked_file`,
  `test_copy_tree_does_not_descend_into_a_linked_directory`,
  `test_extract_runtime_refuses_an_entry_that_climbs_out_of_the_install`.
- **A failed extraction stops the install.** The archive is the only thing
  that delivers the application, so an extraction that fails is raised rather
  than swallowed: reporting success over a stale install is indistinguishable
  to the user from an install that worked. A MISSING archive is different and
  is not fatal, since leaving a working install alone beats breaking it.
  `test_extract_runtime_fails_loudly_when_the_install_cannot_be_written`,
  `test_extract_runtime_fails_loudly_on_an_archive_it_cannot_read`,
  `test_extract_runtime_keeps_an_install_when_no_archive_is_bundled`.
- **A missing payload is a hard failure, never a fallback.** There is no
  last-resort guess at what to install.
  `test_payload_root_fails_loudly_when_there_is_nothing_to_install`,
  `test_install_fails_loudly_with_no_payload_to_install`.
- **Launching the app is detached and rooted in the install directory**, so
  the "launch when finished" option does not tie the new process to the
  installer's lifetime; the launch is reported rather than assumed. It
  used to swallow any failure to start and return nothing, so a launch that
  never happened looked exactly like one that did and the window closed on
  it, leaving no application and no explanation. The executable is given
  `edca_launch.py` exactly as a shortcut gives it; on its own the renamed
  interpreter starts, sits idle and never brings EDCA up, so an install
  missing the script is refused rather than started.
  `test_launch_starts_the_app_detached_in_its_own_directory`,
  `test_launch_reports_a_start_the_system_refused`,
  `test_launch_refuses_an_install_with_no_launch_script`,
  `test_launch_reports_a_missing_executable_without_trying`.
- **Neither terminate ends a process tree.** The tree flag ends the target
  plus everything Windows considers descended from it, decided from a
  recorded parent process id, so the setup program can be taken for a
  descendant and terminated with its target: the application closes
  perfectly and the installer vanishes, leaving no traceback and no error
  report because a terminate is not a crash. It was reaping nothing here,
  since the packaged runtime hosts the API and the tray in process and only
  the development entrypoints spawn children. On the legacy path it was
  worse: that process id comes from a file outliving the process that wrote
  it, so a recycled id would have taken an unrelated tree rather than one
  wrong process.
  `test_neither_terminate_ends_a_process_tree`.

One behaviour is deliberately outside that list: every long operation runs
on a worker thread and reports back through signals, so the window stays
responsive without re-entering the event loop from inside the copy. The
worker is Qt, so it sits in `installer/ui` outside the coverage gate. The one
property that matters is asserted anyway in
`tests/installer/test_worker_threading.py`: **the outcome is delivered on the
interface thread.** A Qt signal connected to a bare callable has no receiver
whose thread affinity Qt can consult, so it degrades to a direct connection
and runs in the sender's thread. That put widget calls and modal dialogs on
the worker thread; it also made the cleanup join the very thread it ran on. Every
worker signal is now connected to a bound method of `OperationRunner`, which
lives on the interface thread. The thread is joined before the callback
runs so a callback may safely close the window. What the worker drives (the
phase spans and the per-file progress) is gated:
`test_copy_tree_reports_progress_across_the_phase`,
`test_scaled_maps_progress_into_the_phase_span`.

---

## 4. Other useful documentation

- **Development workflows and tooling**  
  [`DEVELOPMENT.md`](DEVELOPMENT.md)  
  - How to run backend and frontend in development.
  - The Windows build pipeline: `python buildexe.py` (the runtime
    archive) then `python buildinstaller.py` (GUI installer), with the
    installer UI sources under `installer/`.
  - Lint/type-checking commands.

- **Testing**  
  [`TESTING.md`](TESTING.md)  
  - How to run the suites (`python -m pytest -q` from the repository root,
    which runs the backend and the setup program under one gate) and what
    the 100% coverage gate covers.

- **Technical debt**  
  [`TECH_DEBT.md`](TECH_DEBT.md)  
  - What is still open, what only looks like debt and what is deliberate
    and should not be "fixed".

- **GameGlass integration**  
  [`GameGlass-Integration.md`](GameGlass-Integration.md:1)
  - How to use EDCA’s APIs and live update long-poll endpoint from GameGlass shards.
  - Which endpoints to call for system lists, site data and aggregated commodities.

- **Project setup**  
  [`PROJECT_SETUP.md`](PROJECT_SETUP.md:1)  
  - Environment prerequisites.
  - Initial setup steps for contributors.

- **Top-level README**  
  [`README.md`](README.md:1)  
  - What EDCA is, how to install and run it as an end user.
  - Links to the architecture docs and development notes.

---

## 5. Suggested reading order

For a new contributor (or a future you coming back to the project):

1. Start here, in this overview, to understand the major moving parts.
2. Read:
   - [`ARCHITECTURE_1_backend.md`](ARCHITECTURE_1_backend.md:1) if you are working on parsing, ingestion, APIs or persistence.
   - [`ARCHITECTURE_2_frontend_and_runtime.md`](ARCHITECTURE_2_frontend_and_runtime.md:1) if you are working on the React UI, Fleet Carriers panel or the Qt/runtime stack.
   - Section 3 above if you are working on the setup program.
3. Use the inline file/line links in those docs to jump directly to concrete implementations and tests.

This keeps `ARCHITECTURE.md` small and navigational, while the split backend/frontend documents carry the full architectural detail.

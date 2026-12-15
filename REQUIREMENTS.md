# Colonisation logistics: requirements

Status: **baselined, revision 1.** Changes from here arrive as numbered
amendments in Appendix D with a reason; no silent edits. Requirement numbers
are never reused: a dropped requirement keeps its number, marked retired.

## 1. Introduction

### 1.1 Purpose

EDCA already knows two things it never puts side by side: what each
construction site still needs and what the commander's fleet carrier is
holding. The commander does that arithmetic by hand, then works out how many
runs are left and roughly when the build will finish. This specification
covers the features that do that arithmetic for them, using only data the
game already writes to the commander's own machine.

### 1.2 Intended audience

The maintainer, who decides what is built; whoever implements it, who builds
from section 3 and tests against the acceptance criteria beneath each
requirement.

### 1.3 Scope

In scope, as six features:

1. Carrier stock against site need, per commodity (FR-001 to FR-009)
2. Suggested carrier buy orders (FR-010 to FR-013)
3. Trips left at the current ship's cargo capacity (FR-020 to FR-024)
4. Delivery rate and projected finish (FR-030 to FR-035)
5. Alerts on the web UI (FR-050 to FR-055)
6. Export of the shopping list (FR-060 to FR-062)

**Out of scope:**

- A remembered record of where commodities were seen for sale (FR-040 to
  FR-047, retired). The prices exist only in `Market.json` for the last market
  opened (M-5), so the record could never be rebuilt from the journals; it
  would be the first data EDCA holds that it cannot derive. Decided by the
  maintainer on 2026-12-15.
- Cargo already loaded in the commander's ship. Carrier stock only; the
  `Cargo` event's inventory has not been measured. Decided 2026-12-15.
- Placing, changing or cancelling carrier orders. The game exposes no way to
  do so; EDCA only reads.
- Any data source other than the journals and the companion files beside them
  (`Market.json`). No Inara, no EDSM, no Spansh, no community database.
- Any new outbound network request. The update check stays the only one.
- Sharing or syncing between commanders or machines. Export is a local file
  or the clipboard; nothing is sent.
- Route planning, jump plotting or choosing where to buy.
- Push notifications to a device when the web UI is not open.

### 1.4 Definitions

| Term | Meaning |
|---|---|
| Commodity key | The single normalised identifier for a commodity, produced by one function (FR-001). |
| Remaining amount | For one commodity at one site: required minus provided, never below zero. Already computed as `Commodity.remaining_amount`. |
| System need | For one commodity in one star system: the sum of its remaining amount over every incomplete site in that system. |
| Carrier stock | The tonnage of a commodity in the commander's carrier hold, as the Cargo tab already derives it. |
| Shortfall | System need minus carrier stock, never below zero. |
| Surplus | Carrier stock minus system need, never below zero. |
| Cargo capacity | The `CargoCapacity` field of the newest `Loadout` event. |
| Trip | One full load of the current ship carried to a site. |
| Contribution | One `ColonisationContribution` journal event: a timestamp, a market ID and a list of commodity amounts. |
| Session | The span from the newest `LoadGame` event to now. |
| Rate window | The contributions made during the session. |
| Delivery rate | Tonnes contributed per hour over the rate window. |
| Departure lead time | How long before a booked carrier jump departs its alert appears: 5 minutes by default, a setting. |

### 1.5 References

- `DECISIONS-TRADEOFFS.md`: the standing decisions this document must not
  contradict, above all "The journals are the only source", "One outbound
  request: the update check" and "The database is derived data".
- `ARCHITECTURE_1_backend.md`: the ingestion pipeline.

## 2. Overall description

### 2.1 Product perspective

An extension of EDCA's existing backend and web UI. No new process, window or
port. The new computations sit in services beside the existing colonisation
and carrier services and reach the page through the existing API and
long-poll change bus.

### 2.2 User classes

One: the commander running colonisation build-outs, reading the web UI on the
PC or on a tablet beside the cockpit. They may not change game state through
EDCA.

### 2.3 Operating environment

Unchanged: Windows install or Linux Flatpak; the page in any current browser on
the PC or a device on the same network.

### 2.4 Constraints

- C-1: Data comes from the journals and `Market.json` only.
- C-2: No new outbound network request.
- C-3: Layering and the 400-line module limit hold, enforced by the existing
  structural tests.
- C-4: The backend gate stays at 100% statement and branch coverage.
- C-5: One home per value: thresholds, windows and caps are named constants
  or settings, never literals in logic.

### 2.5 Measured facts this document rests on

Each was observed on 2026-12-15 against the maintainer's own journal folder
(114 journal files) and the source as it stands at `e40de88`.

| # | Fact | Where seen |
|---|---|---|
| M-1 | `Loadout` carries `CargoCapacity`; it changes with refits (one Cutter reads 64, 192, 256 and 0 at different times) and is 0 for combat fits. | Journal `Loadout` events |
| M-2 | `ColonisationContribution` carries a timestamp, a `MarketID` and per-commodity `Amount`; 504 exist in the folder. | Journal events |
| M-3 | The database stores no contribution history: its only tables are `construction_sites` and `metadata`. | `colonisation_db.py:231`, `:247` |
| M-4 | A schema version change deletes the database and re-imports every journal. | `colonisation_db.py:144`; DECISIONS-TRADEOFFS.md "The database is derived data" |
| M-5 | The journal's `Market` event names the station only. Commodity prices and stock exist only in `Market.json`, which holds the most recently opened market and nothing else. | Journal `Market` event; `Market.json` (378 items) |
| M-7 | Commodity names arrive in three spellings: `$aluminium_name;` (depot), `$ComputerComponents_name;` (contribution), `tritium` (`MarketBuy`). | Journal events |
| M-8 | Three separate normalisers exist and disagree: `colonisation_mapping.py:24` and `market_export_service.py:53` keep underscores; `carrier_naming.py:86` removes them along with spaces. | Source |

M-6 (star positions on jump events) is retired with feature 5.

### 2.6 Assumptions

| # | Assumption | Owner | Confirm by |
|---|---|---|---|
| A-1 | The commander's own carrier is the only carrier compared against. | Maintainer | Baseline |
| A-2 | Mobile browsers will not play a sound until the page has had one tap. This is a hypothesis about browser autoplay policy, untested on the maintainer's tablet. | Implementer | Before FR-053 is built |

## 3. Requirements

### 3.1 Feature 1: carrier stock against site need

**FR-001 One commodity key**
Priority: Must
Requirement: The backend shall derive every commodity key, wherever it is
used, through one normalisation function.
Rationale: M-8. Features 1 and 2 join colonisation data to carrier data on this
key; three disagreeing functions make the join wrong for any commodity whose
name contains an underscore.
Acceptance: Given the inputs `$aluminium_name;`, `$Aluminium_Name;`,
`aluminium` and ` Aluminium `, when each is normalised, then all four give
`aluminium`. Given `$ComputerComponents_name;` and `computercomponents`, both
give `computercomponents`.
Verified by: a unit test of the function; a structural test that fails when a
second function strips a `_name` suffix, proved by planting one.

**FR-002 Comparison per commodity**
Priority: Must
Requirement: When the web UI requests a system's shopping list, the backend
shall report for each commodity its system need, carrier stock, shortfall and
surplus.
Acceptance:
```
Given a system with two incomplete sites
  And site A needs 3,000 t of steel remaining and site B needs 1,000 t
  And the carrier stock of steel is 2,500 t
When the shopping list for that system is requested
Then steel shows system need 4,000, carrier stock 2,500, shortfall 1,500, surplus 0
```
Verified by: an application-layer test with fake repositories.

**FR-003 Completed sites excluded**
Priority: Must
Requirement: The backend shall exclude completed and failed sites from system
need.
Acceptance: Given site A complete with 500 t of steel unprovided, when the
list is requested, then site A adds nothing to system need.

**FR-004 Surplus reported**
Priority: Should
Requirement: Where carrier stock of a needed commodity exceeds system need,
the web UI shall show the surplus beside that commodity.
Acceptance: Given system need 200 t of titanium and carrier stock 900 t, then
titanium shows surplus 700 and shortfall 0.

**FR-005 No carrier**
Priority: Must
Requirement: If the commander has no carrier known to EDCA, then the backend
shall report carrier stock as unknown rather than zero.
Rationale: The house rule "A reading the journal did not carry is left out".
Acceptance: Given no `CarrierStats` event in any journal read, when the list is
requested, then each commodity's carrier stock is absent.

**FR-006 Stale carrier reading**
Priority: Must
Requirement: While the carrier stock comes from a market export older than the
newest carrier trade event, the web UI shall show the age of the carrier
reading beside the comparison.
Rationale: The Cargo tab already states the age of its reading; the comparison
inherits the same honesty.
Acceptance: Given the carrier market export read at 20:00 and a `MarketSell`
to the carrier at 21:10, then the comparison shows the reading's age.

**FR-007 No carrier, said on screen**
Priority: Must
Requirement: While carrier stock is unknown, the web UI shall say that no
carrier has been seen.
Acceptance: Given FR-005's case, then the comparison names the reason in place
of the carrier column.

**FR-008 Hold never read** (added, D-2)
Priority: Must
Requirement: If the commander's carrier is known but its hold has never been
read from its own market export, then the backend shall report carrier stock
as unknown rather than zero.
Acceptance: Given a carrier with no usable market export and an open buy
order for 1,000 t of steel, then steel's carrier stock and shortfall are
absent and its open order still reads 1,000 t.
Verified by: `test_logistics.py::test_fr008_a_hold_never_read_is_unknown_while_orders_still_show`

**FR-009 Hold never read, said on screen** (added, D-2)
Priority: Must
Requirement: While the carrier's hold has never been read, the web UI shall
tell the commander to dock at the carrier and open its commodity market.

### 3.2 Feature 2: suggested carrier buy orders

**FR-010 Suggestion list**
Priority: Must
Requirement: The web UI shall list, for the selected system, each commodity
with a shortfall above zero and its shortfall in tonnes, ordered by shortfall
largest first.
Acceptance: Given shortfalls steel 1,500, titanium 0 and CMM composite 4,200,
then the list reads CMM composite 4,200, then steel 1,500; titanium is absent.

**FR-011 Existing buy order netted**
Priority: Should
Requirement: Where the carrier already has an open buy order for a commodity,
the web UI shall show the outstanding order beside the shortfall.
Acceptance: Given shortfall 1,500 t of steel and an open buy order for 1,000 t,
then steel shows "order open: 1,000 t" and the remaining 500 t not yet ordered.

**FR-012 Advisory only**
Priority: Must
Requirement: The suggestion list shall state on screen that orders are placed
in game.
Verified by: a component test for the text's presence.

**FR-013 Nothing to suggest**
Priority: Must
Requirement: If no commodity has a shortfall, then the web UI shall say the
carrier holds everything the system needs.

### 3.3 Feature 3: trips left

**FR-020 Cargo capacity read** (amended, D-1)
Priority: Should
Requirement: The backend shall take the current cargo capacity from the
`CargoCapacity` of the newest `Loadout` event in the recent journal window.
Acceptance: Given `Loadout` events with capacities 64 then 256, then the
current capacity is 256.

**FR-021 Trips for the system need**
Priority: Should
Requirement: While the current cargo capacity is above zero, the web UI shall
show the trips left for the selected system as total system need divided by
cargo capacity, rounded up.
Rationale: System need, not shortfall: a trip is a delivery to a site, whether
the tonnes come from the carrier or a station.
Acceptance: Given total system need 10,976 t and capacity 784 t, then trips
left reads 14. Given 10,977 t, it reads 15.

**FR-022 No cargo rack**
Priority: Should
Requirement: If the current cargo capacity is zero, then the web UI shall say
the current ship carries no cargo instead of a trip count.
Acceptance: Given capacity 0, then no number is shown and no division occurs.

**FR-023 Capacity unknown**
Priority: Should
Requirement: If no `Loadout` event has been read, then the web UI shall say
the ship's capacity is not yet known.

**FR-024 Capacity source shown**
Priority: Could
Requirement: The web UI shall name the ship whose capacity is used.
Acceptance: Given the newest `Loadout` for ship name "Indomitable Leviathan"
with capacity 1,216, then the trips line names that ship.

### 3.4 Feature 4: delivery rate and projected finish

**FR-030 Contributions read** (amended, D-1)
Priority: Should
Requirement: The backend shall read the session's contributions, each with its
timestamp, market ID and commodity amounts, from the recent journal window.
Acceptance: Given the contribution of 2026-05-31T19:22:31Z at market
3959096834 with five commodities totalling 772 t, then that contribution
counts 772 t.

**FR-031 Duplicate contribution ignored**: retired by D-1. Nothing is stored,
so nothing can be stored twice.

**FR-032 Delivery rate**
Priority: Should
Requirement: The backend shall compute the delivery rate for a system as the
tonnes contributed to its sites within the rate window divided by the hours
from the first to the last contribution in that window.
Acceptance: Given a `LoadGame` at 18:50 and contributions of 700 t at 19:00,
700 t at 19:30 and 700 t at 20:00, then the rate is 2,100 t over 1 hour:
2,100 t/h. A contribution at 18:40 is outside the window and not counted.

**FR-033 Projected finish**
Priority: Should
Requirement: While the delivery rate is above zero, the web UI shall show the
projected hours of play to finish as total system need divided by the rate.
Acceptance: Given system need 4,200 t and rate 2,100 t/h, then the projection
reads 2 hours.

**FR-034 Too few contributions**
Priority: Should
Requirement: If the rate window holds fewer than two contributions to the
system, then the web UI shall say there is not yet enough delivery history
this session to project a finish.
Rationale: One point gives no interval; FR-032 would divide by zero.

**FR-035 Projection is hours of play**
Priority: Should
Requirement: The web UI shall label the projection as hours of play, not a
clock time.
Rationale: The rate is measured while playing; it says nothing about when the
commander will next play.

### 3.5 Retired: FR-040 to FR-047

Feature "where commodities were seen for sale", dropped before baseline. See
the out-of-scope list in 1.3.

### 3.6 Feature 5: alerts

**FR-050 Commodity complete**
Priority: Could
Requirement: When a commodity's remaining amount at a site reaches zero, the
web UI shall show a banner naming the commodity and site.

**FR-051 Site complete**
Priority: Could
Requirement: When a site becomes complete, the web UI shall show a banner
naming the site.

**FR-052 Carrier departure**
Priority: Could
Requirement: When a booked carrier jump comes within the departure lead time
of departure, the web UI shall show a banner with the destination and the
time left.
Acceptance: Given the default lead time and a jump departing at 21:15, then
the banner appears at 21:10 and not before.

**FR-053 Sound**
Priority: Could
Requirement: Where the commander has enabled alert sounds in Settings, the web
UI shall play a sound with each banner.
Acceptance: Default off. A-2 decides whether enabling it also needs a tap.

**FR-054 Not on first load**
Priority: Could
Requirement: The web UI shall raise no alert for a state that already held
when the page loaded.
Rationale: Opening the page on a system with ten finished commodities must not
show ten banners.

**FR-055 Alert settings**
Priority: Could
Requirement: The web UI shall let the commander turn each alert kind off and
set the departure lead time in Settings, persisted in the browser like the
keep-awake setting.

### 3.7 Feature 6: export

**FR-060 Copy as text**
Priority: Could
Requirement: When the commander chooses Copy on the shopping list, the web UI
shall place on the clipboard one line per commodity: name, system need,
carrier stock and shortfall.
Acceptance: Given steel 4,000 / 2,500 / 1,500, the line reads
`Steel: need 4,000 t, carrier 2,500 t, short 1,500 t`.

**FR-061 Save as CSV**
Priority: Could
Requirement: When the commander chooses Save CSV, the web UI shall download a
CSV with a header row and the same four columns as FR-060.

**FR-062 Clipboard refused**
Priority: Could
Requirement: If the browser refuses clipboard access, then the web UI shall
say so and offer Save CSV instead.
Rationale: The clipboard API needs a secure context, which plain-HTTP LAN
access is not; the keep-awake feature meets the same limit.

### 3.8 Non-functional requirements

**NFR-PERF-001** When the shopping list for a system of up to 30 sites with up
to 40 commodities each is requested, the backend shall answer within 100 ms at
the 95th percentile, measured by a benchmark test over a generated fixture on
the development machine.

**NFR-PERF-002** Retired by D-1: the import is unchanged.

**NFR-CAP-001** Retired with feature 5.

**NFR-PRIV-001** EDCA shall make no outbound network request beyond the
existing update check, verified by the existing network tests plus a test over
each new service that fails on any socket use.

**NFR-MAINT-001** The backend gate stays at 100% statement and branch
coverage; new modules stay within the 400-line limit; the frontend's new
pure functions carry Vitest tests.

## Appendix B: open questions

None open. Answered by the maintainer on 2026-12-15:

| # | Question | Answer |
|---|---|---|
| Q1 | Where do sightings live? | Not built: feature dropped. |
| Q2 | Build the sightings feature this round? | No. |
| Q3 | What is the rate window? | This session: since the newest `LoadGame`. |
| Q4 | What is the market cap? | Not needed: feature dropped. |
| Q5 | What is the departure lead time? | 5 minutes by default, a setting. |
| Q6 | Count cargo already in the ship? | Not this round. |

## Appendix C: priorities

| MoSCoW | Requirements |
|---|---|
| Must | FR-001 to FR-003, FR-005 to FR-009, FR-010, FR-012, FR-013 |
| Should | FR-004, FR-011, FR-020 to FR-023, FR-030 to FR-035 |
| Could | FR-024, FR-050 to FR-055, FR-060 to FR-062 |
| Won't this time | Everything in the out-of-scope list in 1.3 |

## Appendix D: amendments

**D-1 (2026-12-15): read the session from the journal window, store nothing.**
FR-020 and FR-030 are reworded; FR-031 is retired; NFR-PERF-002 is retired.
Reason, measured: Q3 set the rate window to the session. The newest
`LoadGame` sits in the newest journal file, with the last three sessions 0, 1
and 2 files back out of 114. The carrier endpoints already parse the newest 25
journal files on every request (`api/carriers.py`), so every contribution in
the window is already within reach. Storing them would have added a table, a
schema bump and a full re-import (M-4) for data that is never older than the
window. The cost: a session spanning more than 25 journal files would count
only its newest 25.

**D-2 (2026-12-15): a carrier whose hold was never read.** FR-008 and FR-009
are added. Reason, measured: run over the maintainer's real journals, the
carrier resolved with no usable market export, so the carrier views' hold fell
back to what trade orders imply and carried no read time
(`carrier_hold.py:109`). FR-005 covered only an unknown carrier; without
FR-008 every commodity would have shown 0 t on board, a reading nobody took.

## Build order

1. FR-001: one commodity key, replacing the three normalisers.
2. Features 1 and 2: domain functions, then an application service, then the
   API, then the page.
3. Feature 3, then feature 4.
4. Features 6 and 5 (page only).

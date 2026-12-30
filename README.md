# Arsenal

> 🇫🇷 **Version française : [README.fr.md](README.fr.md)**

[![License: MIT](https://img.shields.io/github/license/antoinevalentinHA/arsenal?color=blue)](./LICENSE)
[![Home Assistant](https://img.shields.io/badge/Home_Assistant-system-41BDF5?logo=home-assistant&logoColor=white)](https://www.home-assistant.io/)
[![Arsenal Contracts](https://github.com/antoinevalentinHA/arsenal/actions/workflows/contracts_all.yml/badge.svg)](https://github.com/antoinevalentinHA/arsenal/actions/workflows/contracts_all.yml)
[![Arsenal Banc HA](https://github.com/antoinevalentinHA/arsenal/actions/workflows/banc_ha.yml/badge.svg)](https://github.com/antoinevalentinHA/arsenal/actions/workflows/banc_ha.yml)
[![Arsenal Validation](https://github.com/antoinevalentinHA/arsenal/actions/workflows/validation.yml/badge.svg)](https://github.com/antoinevalentinHA/arsenal/actions/workflows/validation.yml)
[![Arsenal Doctrine](https://github.com/antoinevalentinHA/arsenal/actions/workflows/doctrine.yml/badge.svg)](https://github.com/antoinevalentinHA/arsenal/actions/workflows/doctrine.yml)
[![Arsenal Docs](https://github.com/antoinevalentinHA/arsenal/actions/workflows/docs.yml/badge.svg)](https://github.com/antoinevalentinHA/arsenal/actions/workflows/docs.yml)

> A home run by Home Assistant — and held to the standards of serious software.

**Arsenal is an in-production Home Assistant configuration for a family home.** It covers heating, domestic hot water, air conditioning, ventilation, irrigation, energy, security, presence, a robot vacuum, indoor and outdoor measurement, dashboards and infrastructure observability.

It is a complete system, observable file by file — and governed like software.

Everything rests on two notions. A **contract** is a document stating what a domain (heating, alarm…) must do, and what it must never do. A **checker** is a script that verifies part of those rules in the files.

*As of 29 December 2026: 35 domains, 301 contract files, 91 checkers, about 80,000 lines of YAML excluding blanks and comments ([what these numbers count](#by-the-numbers)).*

> 📖 The full documentation is written in French. This page is an English entry point; deeper documents (contracts, architecture, audits) remain in French, and each is linked below.

![Arsenal home dashboard — modes, thermal comfort, temperatures, openings and lights](00_documentation_arsenal/ui/captures/accueil.png)<br>
*Home dashboard: the current state of the house. The menu at the top leads to the other domains.*

---

## Why

Home Assistant is powerful, and that is exactly what makes it easy to let drift: automations triggering other automations, logic scattered across the UI, scripts and helpers, entities nobody remembers the purpose of. The debt builds up, unseen, until something breaks. Arsenal answers one question: **how do you build a Home Assistant setup that stays maintainable, observable and coherent for years?**

---

## What makes Arsenal different

Arsenal is built on a small set of non-negotiable principles. They are documented in the repository, not just claimed here.

- **Contract-driven architecture.** A domain gets a written contract *before* it gets code. If the implementation contradicts the contract, the implementation is wrong — not the contract. This is the rule for anything new; a few older domains were put under contract after the fact. See [`contrats/index.md`](00_documentation_arsenal/contrats/index.md).
- **Separation of decision, action, diagnostics and UI.** A single decision authority per domain produces readable states; bounded executors apply them; dashboards observe them. The backend decides, the UI observes — never the reverse. Observing does not rule out commanding: an action card passes on an explicit human request, but carries no business logic of its own. See [`architecture/index.md`](00_documentation_arsenal/architecture/index.md).
- **Manual or automatic, your choice.** For ventilation, air conditioning, heating and the cellar dehumidifier, a card shows who is in charge: Arsenal or you. In automatic mode it shows the decision and the reasons behind it; in manual mode you choose directly (fan low or high, heating comfort or reduced…). Either way there is a single **binding decision** — the one actually applied. The switch is always explicit, and mandatory protections stay active. See [`architecture/03_doctrines/autorite_de_domaine.md`](00_documentation_arsenal/architecture/03_doctrines/autorite_de_domaine.md).
- **Acknowledged commands.** Boiler commands are transactional: each order carries an identifier and waits for its acknowledgement, so a command is never assumed to have run. The cellar dehumidifier, the SwitchBot actuator and requests to the NAS also follow a transactional protocol; irrigation and air conditioning do not. See [`contrats/boiler/`](00_documentation_arsenal/contrats/boiler/README.md).
- **Observability.** Most domains that act on the house have a diagnostic view of their internal decision chain, and the system view exists to surface faults, not to look clean. The [`recorder.yaml`](recorder.yaml) works as an **allowlist**: nothing is recorded by default, every entity is there by choice, most often with its justification.
- **Changelog-driven governance.** Changelogs are a decision memory, not a commit log — a "clean signal" reading of what actually changed. See [`changelog/index.md`](00_documentation_arsenal/changelog/index.md).
- **In-production Home Assistant deployment.** This is a system running today in an actual house, with mains/internet outages, hardware bridges and backup power treated as first-class domains.
- **AI-assisted engineering, human-governed.** Arsenal is not "coded by AI": it is governed by a non-developer human who uses AI as an execution force under strict constraints (no invented IDs, no casual renames, contracts constrain drift, no merging on red CI, the human decides). See the [French README](README.fr.md#maintenu-avec-assistance-ia).

---

## How it fits together

```
┌─────────────────────────────────────────────┐
│  Physical sensors · Integrations · MQTT     │  PERCEPTION
└───────────────────────┬─────────────────────┘
                        │ raw states
                        ▼
┌─────────────────────────────────────────────┐
│  Template sensors · Helpers · Admissibility │  DECISION
└───────────────────────┬─────────────────────┘
                        │ binding decision — made by Arsenal (auto) or by you (manual)
                        ▼
┌─────────────────────────────────────────────┐
│  Automations · Bounded executors            │  EXECUTION
└───────────────────────┬─────────────────────┘
                        │ commands
                        ▼
                     Hardware
```

*The **decision** layer produces one **binding decision** per domain, made by Arsenal in automatic mode and by you in manual mode (see [`autorite_de_domaine.md`](00_documentation_arsenal/architecture/03_doctrines/autorite_de_domaine.md)). **Admissibility** determines whether a decision may be acted on at all; a **bounded executor** carries it to the hardware and never decides.*

Perception measures, decision concludes, execution applies. The UI is not part of this flow: it observes it and, in manual mode, hands in the user's request. Layer and doctrine detail lives in [`architecture/index.md`](00_documentation_arsenal/architecture/index.md).

### By the numbers

Measured on 29 December 2026. These are volumes, not a measure of quality.

| Measure | Value | What it counts |
|---|---:|---|
| Domains | 35 | Those listed on the [domain map](00_documentation_arsenal/navigation/carte_domaines.md). The robot vacuum, already under contract, is not on it yet |
| Areas under contract | 51 | Subjects covered by a contract. Some are cross-cutting (notifications, resilience…), so this is not a number of domains |
| Contract files | 301 | A large domain has several dozen |
| Checkers | 91 | Scripts that check the repository against its rules, all run in CI |
| Configuration YAML | ≈ 168,000 lines | ≈ 80,500 without blanks and comments |
| Python | ≈ 84,000 lines | Checkers, tooling and test bench; third-party integrations excluded |
| Documentation | ≈ 202,000 lines | The Markdown corpus |

Definitions, exact values and the script to recount (in French): [revision report](00_documentation_arsenal/audits/01_rapports/documentation/revision_readme_2026_12.md).

---

## How it is governed

The intended chain is the same everywhere:

**contract → implementation → CI verification → audit → closure.**

Not every domain has gone all the way through it yet.

Contracts are reference documents the code is checked against, and part of that discipline is **executed by the machine**. Only part of it: the [coverage registry](00_documentation_arsenal/audits/REGISTRE_COUVERTURE_VERIFICATION.md) states what is checked and what is not. CI is a boundary, not an oracle — **red CI = forbidden, green CI = ready for human judgement.**

"Forbidden" does not always carry the same force:

| Kind | Examples | When something is off |
|---|---|---|
| Blocking check | contract checkers, test bench, documentation checks | the workflow fails |
| Informational check | heating analysers, YAML style | the gap is reported, the workflow stays green |
| Doctrine only | contract before YAML, quality of the evidence relied upon | only a human can see it |

Nothing on GitHub technically prevents merging on red CI: it is a rule, not a lock.

### Two examples you can trace in the files

**Heating — a central decision.** One [script](10_scripts/chauffage/decision_centrale.yaml) weighs whether the house is being aired, open windows, absence, the stove, presence and thermal need, then concludes: comfort, reduced, or no change. A separate executor carries that conclusion to the boiler. The audit also caught what CI had not: the automatic heating-curve adjustment computed whether conditions were representative, but never read the answer before acting. A real trace confirmed it. The automation now does nothing unless conditions are representative, and the [closure](00_documentation_arsenal/audits/05_clotures/chauffage/cloture_verrou_representativite_courbe.md) records the gap, the fix and its evidence, replayed away from the house; it also states what remains open, the quality of the measured signal.

**Airing the house (opening windows) — a state machine, M0 to M6.** Here the difficulty is time. A window opens, closes, opens again, and Home Assistant restarts in the middle. While it is open, the central decision keeps heating reduced; this pipeline then holds it there for a while: not heating the cold air that just came in, without staying blocked forever. Named steps, rather than a handful of crossing automations:

```
  idle
    │  airing is confirmed
    ▼
   M1  opens the episode, records reference temperatures
    │  windows closed again, state stable
    ▼
   M2  blocks heating and sets the deadlines
    │
    ▼
  block active ◄────────────────────────────────────────┐
    ├─ analysis due ──► M3  keeps or extends ───────────┤
    ├─ reopening ─────► M5  pauses the timers ──► M6 ───┘
    │  deadline reached, windows closed
    ▼
   M4  lifts the block ──► idle

   M0  outside the flow: repairs an inconsistent state, one remediation at a time
```

Once windows are closed again, M6 restarts the analysis for a full settling delay: a measurement taken too soon after a reopening would be refused. The block resumes until its deadline, or slightly beyond it, so that the analysis can take place. The analysis measures how far the rooms have cooled: the bigger the drop, the longer the block is extended.

- **One step sets the block, one lifts it.** M3 may extend, never release. The one exception, provided for in the contract: after a restart, a guard clears a block that has already expired.
- **Deadlines only move later.** A block can be extended, never shortened.
- **Nothing waits mid-run.** Everything is an event, a timer or a stored date, so that a restart should not lose the episode. This is a design intent, only partly tested: over a month of [real data](00_documentation_arsenal/audits/01_rapports/aeration/audit_cloture_episode_bloquee_front_fugitif.md), six restarts in the middle of an episode were all followed by its closure. Resuming a block already in place is checked on the test bench, not yet in the field.
- **No order is sent to heating.** Airing publishes a fact — "block active" — and the central decision takes it into account.

Each step has its own checker: it reads the YAML outside Home Assistant, and only checks the rules it encodes. The test bench plays full episodes, with a window reopened and closed again during the block. Read the [contract](00_documentation_arsenal/contrats/aeration_blocage_chauffage/README.md), the [full diagram](00_documentation_arsenal/schemas_ascii/pipeline_aeration.md) and the [pipeline](11_automations/aeration/blocage_chauffage/pipeline.yaml).

---

## What is proven, and how far

"It works" can mean four things. Arsenal keeps them apart, because none replaces the next:

| Stage | What it establishes | What it does not |
|---|---|---|
| **Static analysis** — scripts read the repository | The invariants actually checked, and only those, hold in the files | Rules no checker covers: having a checker does not mean the whole contract is covered. Nor behaviour: apart from some templates evaluated in isolation, nothing is run |
| **Simulated execution** — the Home Assistant test bench | The versioned YAML reacts as expected, in a real engine, for the scenarios written | Hardware, network, integrations, screens, missing scenarios, or what is actually deployed |
| **Field validation** — observing the house | What happened, with the loaded version, in that day's conditions | What has not happened yet. And traces fade: the Recorder keeps 30 days of history |
| **Audit and closure** — a written human judgement | The gap, the decision, the evidence retained and the reservations | Nothing beyond its evidence: a closure creates none, and can be retracted |

Those 30 days are the live state history. The NAS keeps something else: successive versions of the configuration and documentation, without the Recorder database. An older state can only be found in a full Home Assistant backup, if it was recorded and if a backup covers the period.

The last row of the table is not theoretical. A work item on hot-water disinfection after a holiday was closed, then [reopened](00_documentation_arsenal/audits/04_chantiers/ecs/chantier_desinfection_hebdo_et_retour.md): the field evidence it relied on was impossible. It was closed 18 minutes after the last change, but this disinfection only triggers after six days away.

**The test bench.** The [test bench](tools/banc_ha/README.md) (*banc d'essai*, hence the "Banc HA" badge) loads the repository's real automations, scripts, templates and helpers into a pinned Home Assistant core, then replays outages, restarts and reloads on a controlled clock: 72 hours go by in seconds. It runs on every YAML change. It first checks that they all load, because an invalid automation does not fail loudly — it simply never runs. Then come outage and recovery scenarios, for part of the domains: 892 tests as of 29 December 2026. MQTT, the alarm panel and the dashboards are not loaded, and hardware commands are recorded, never executed: a green test is simulated evidence, not field validation.

**Merged is not deployed.** Merged on `main`, present on the machine, loaded in Home Assistant and validated in real conditions are four distinct states. A green badge speaks for the repository, never for the house.

---

## The software ecosystem

One principle throughout: **Arsenal decides; satellites carry, measure or execute.** They do not all play the same role.

**Runtime dependencies** — they actually run; without them, a domain loses data or commands. The forks carry fixes upstream has not shipped; these are proposed upstream whenever upstream can take them.

| Role | What runs | Origin |
|---|---|---|
| Air conditioning | fork [`ha_airstage`](https://github.com/antoinevalentinHA/ha_airstage) | [`danielkaldheim/ha_airstage`](https://github.com/danielkaldheim/ha_airstage) |
| Backup battery | fork [`hassio-bluetti-bt`](https://github.com/antoinevalentinHA/hassio-bluetti-bt), with the upstream library published on PyPI | [`Patrick762/hassio-bluetti-bt`](https://github.com/Patrick762/hassio-bluetti-bt) · [`Patrick762/bluetti-bt-lib`](https://github.com/Patrick762/bluetti-bt-lib) |
| Air quality | fork [`atmofrance`](https://github.com/antoinevalentinHA/atmofrance) | [`sebcaps/atmofrance`](https://github.com/sebcaps/atmofrance) |
| Electricity metering | fork [`ha-linky`](https://github.com/antoinevalentinHA/ha-linky), an add-on running beside Home Assistant | [`bokub/ha-linky`](https://github.com/bokub/ha-linky) |
| Car | official release, no fork | [`audiconnect/audi_connect_ha`](https://github.com/audiconnect/audi_connect_ha) |

**Hardware bridges** — they talk to the devices and decide nothing.

- [`boilerack`](https://github.com/antoinevalentinHA/boilerack) — Viessmann boiler, on a Raspberry Pi, with every command acknowledged. The former bridge, `boiler-bridge` (private repository), no longer writes anything; its external watchdog is still in service.
- [`rainbird-esp32-elegoo`](https://github.com/antoinevalentinHA/rainbird-esp32-elegoo) — ESP32 firmware to the Rain Bird controller, derived from [`rainbird-esp32`](https://github.com/antoinevalentinHA/rainbird-esp32), itself based on [`maillme/rainbird-esp32`](https://github.com/maillme/rainbird-esp32).
- Four ESP32 Bluetooth gateways, whose ESPHome configuration lives [in this repository](esphome/).

**Infrastructure** — a NAS pipeline extracts the configuration from Home Assistant backups, keeps its successive versions and compares them. Its repository is private; its contract and documentation are here: [`outils_externes/`](00_documentation_arsenal/outils_externes/README.md).

**Contribution forks** — used to propose fixes upstream; Arsenal does not run them: [`bluetti-bt-lib`](https://github.com/antoinevalentinHA/bluetti-bt-lib) and [`audi_connect_ha`](https://github.com/antoinevalentinHA/audi_connect_ha).

**Reusable extractions** — patterns taken out of Arsenal, usable without knowing anything about it:

- [`ha-self-parametrized-template-sensors`](https://github.com/antoinevalentinHA/ha-self-parametrized-template-sensors) — template sensors auto-parametrized by `this.entity_id`.
- [`ha-state-archive`](https://github.com/antoinevalentinHA/ha-state-archive) — Home Assistant state archiving, audit and versioning pipeline.
- [`ha-archive-search`](https://github.com/antoinevalentinHA/ha-archive-search) — search engine over the archived versions.

These are one-off extractions: Arsenal stays a system, not a library.

The reference on governed components and their boundaries is [`ecosysteme_depots_satellites.md`](00_documentation_arsenal/architecture/ecosysteme_depots_satellites.md).

---

## Interface preview

A few real views, captured in July and December 2026; several of the July screens have changed since. They are **dense by design**: the UI observes states, it does not compute them.

<details>
<summary>See the screenshots</summary>

![Ventilation — authority in automatic mode](00_documentation_arsenal/ui/captures/vmc-autorite-auto.png)<br>
*Ventilation — automatic mode: Arsenal holds authority and shows not just its verdict ("not required") but the conditions behind it — bathroom humidity, living-room CO₂. The humidity gap with outside is shown for information; outdoor pollution, however, can suspend high speed.*

![Ventilation — manual takeover](00_documentation_arsenal/ui/captures/vmc-autorite-manuel.png)<br>
*Ventilation — manual mode: authority handed to the user; the domain is commanded directly (Low / High) and the card names the binding decision. Same card, two possible holders.*

![Heating — manual takeover](00_documentation_arsenal/ui/captures/chauffage-autorite.png)<br>
*Heating — manual mode: same authority model, domain-appropriate controls (Comfort / Reduced); here "Reduced" is selected.*

![Window airing — heating block diagnostic](00_documentation_arsenal/ui/captures/aeration-diagnostic.png)<br>
*Window airing — diagnostic, here idle: the pipeline described above, seen from the screen. Heating block, temperature-drop analysis, summary.*

![Weather leaderboard — persistent top-10 of climate records](00_documentation_arsenal/ui/captures/meteo-palmares.png)<br>
*Weather leaderboard: not today's weather but the home's climate memory — a persistent top-10 (heat, cold, warm nights, rainfall), ranked and dated on the backend, rendered read-only. Dates are French display strings derived server-side; the card applies no formatting of its own. The selector is pure interface context — it drives nothing.*

![Air conditioning — main view: state, decision and verdict](00_documentation_arsenal/ui/captures/climatisation-principal.png)<br>
*Air conditioning — main (automatic mode): authority held by Arsenal; the backend decides and shows its verdict (here "off"); the UI observes.*

![Air conditioning — diagnostic: decision, thresholds, fan and blocks](00_documentation_arsenal/ui/captures/climatisation-diagnostic.png)<br>
*Air conditioning — diagnostic: decision, thresholds and needs, fan, blocks. Same domain, two reading depths.*

![Domestic hot water — temperature and history](00_documentation_arsenal/ui/captures/ecs-principal.png)<br>
*Domestic hot water: temperature, history and recirculation status.*

![Robot vacuum — shortcuts, launch and mission setup](00_documentation_arsenal/ui/captures/aspirateur-principal.png)<br>
*Robot vacuum: the screen composes a mission and sends the request; the backend accepts or refuses it, and the last reason is shown in plain words.*

![System view — infrastructure observability](00_documentation_arsenal/ui/captures/systeme.png)<br>
*System: infrastructure observability — Raspberry Pi, critical systems, connectivity, integrations. Unstaged: the audit is clean, but the NAS, Bluetooth and RF are degraded, and battery monitoring reports a low level. That is exactly what a view whose job is to see is supposed to do — an observability page that has never caught anything proves nothing.*

![Boiler bridge in July 2026 — combustion, transactions and supervision](00_documentation_arsenal/ui/captures/systeme-boiler-bridge.png)<br>
*Boiler bridge, July 2026: a view of the former bridge, replaced by Boilerack in September. The "Transactions" section is gone from the screen; acknowledgement itself remains the rule ([`contrats/boiler/`](00_documentation_arsenal/contrats/boiler/README.md)).*

</details>

---

## What you can take away

Several patterns can be picked independently of the rest:

- **Decision / bounded-action separation** — doctrine in [`architecture/index.md`](00_documentation_arsenal/architecture/index.md), demonstrated in [`contrats/chauffage/`](00_documentation_arsenal/contrats/chauffage/README.md).
- **Physical commands hardened by transactional ACK** — a command is never assumed to have run; mechanism in full in [`contrats/boiler/`](00_documentation_arsenal/contrats/boiler/README.md).
- **Explicit state machine** instead of tangled automations — [`contrats/aeration_blocage_chauffage/`](00_documentation_arsenal/contrats/aeration_blocage_chauffage/README.md).
- **Configuration test bench** — load your real YAML into a real Home Assistant engine and replay outages in it — [`tools/banc_ha/`](tools/banc_ha/README.md).
- **Main / diagnostic / settings dashboard triplet** per domain — [`18_lovelace/dashboards/chauffage/`](18_lovelace/dashboards/chauffage/).
- **Persistent leaderboard rendered read-only** — a backend pipeline closes each calendar day and ranks it into a top-10; the Lovelace cards only read. The *pattern* is reusable, the YAML is not.
- **Allowlist recorder**, entity by entity — [`recorder.yaml`](recorder.yaml).

Some patterns have even been extracted into standalone repositories: see [the software ecosystem](#the-software-ecosystem).

---

## What Arsenal is *not*

- **Not an install to copy.** Entities, IPs, MQTT topics, devices and domain choices are specific to one house. What is reusable is the patterns, the invariants and the method. The measurement and observability layers carry over cheaply — they are instantiated per location through an identifier suffix — but the decision domains are wired to this house's heating topology, appliances and room layout. Moving them to another house is a contained rewrite, not a copy.
- **Not a showcase.** Arsenal is not optimized for screenshots; it is optimized to stay maintainable and governable years after being built.
- **Not Home Assistant documentation.** The official docs remain the reference for integrations and Lovelace. Arsenal is about system architecture.
- **Not uniformly finished.** Some work items are closed, others in progress, and some domains have never been audited — and this is written plainly in the domain map and the work registry.

---

## Documentation & navigation

The documentation is the system's source of truth. It is written in French; the main entry points are:

- [`00_documentation_arsenal/README.md`](00_documentation_arsenal/README.md) — corpus home and authority.
- [`navigation/carte_domaines.md`](00_documentation_arsenal/navigation/carte_domaines.md) — the domain map and its hubs.
- [`contrats/index.md`](00_documentation_arsenal/contrats/index.md) — the index of functional contracts.
- [`architecture/index.md`](00_documentation_arsenal/architecture/index.md) — layers, topology, doctrines.
- [`audits/index.md`](00_documentation_arsenal/audits/index.md) — the audit cycle, from reports to closures.
- [`audits/REGISTRE_CHANTIERS.md`](00_documentation_arsenal/audits/REGISTRE_CHANTIERS.md) — the work tracker: what is actually open today.
- [`changelog/index.md`](00_documentation_arsenal/changelog/index.md) — the versioned history (canon).

For the full narrative — what the system does day to day, covered domains, dashboards & observability, and the AI-assisted engineering framing — read the **[French README](README.fr.md)**.

---

## Discussion

Architecture presentation and discussion on the Home Assistant forum: [Arsenal — a contract-driven architecture for Home Assistant](https://community.home-assistant.io/t/arsenal-a-contract-driven-architecture-for-home-assistant/1011597).

---

## License

MIT — the patterns are free to reuse.

Arsenal is published to share a way of architecting Home Assistant, not a house. The goal is not to be reproduced. The goal is to be studied.

# Maintenance Goblin — Project Context

## Product

Maintenance Goblin is a lightweight Windows 10/11 desktop maintenance utility written in Python. It provides a friendly dashboard around legitimate Windows tools while favouring safety, transparency, and conservative defaults over “PC optimizer” claims.

- Current source version: `0.3.1`
- Entry point: `src/maintenance_goblin.py`
- Release artifact: `MaintenanceGoblin.exe`

The [v0.3.1 HUD release](https://github.com/uxillary/maintenance-goblin/releases/tag/v0.3.1) is the latest public build. The owner authorized unsigned publication for this version. Both public downloads match the tested files. Build and test evidence is recorded in [docs/M05A_ACCEPTANCE.md](docs/M05A_ACCEPTANCE.md).

Release decision (2026-12-14): after local testing, the owner explicitly approved publishing the unsigned v0.3.0 build. [The release](https://github.com/uxillary/maintenance-goblin/releases/tag/v0.3.0) contains the exact tested `dist/uac-fix/MaintenanceGoblin.exe`, SHA-256 `76d1a5dfb7418827e6e79088ab464743e719d7156017bb4c976d78427e59f975`, and its checksum. This manual, version-specific exception leaves signing scripts and the automated production workflow fail-closed; no signing credentials are configured. Website metadata/downloads identify v0.3.0 and disclose the unsigned build. Earlier NO-GO statements below describe historical technical acceptance, superseded only as a publication decision. Unverified Windows/accessibility/DPI checks remain recorded in `docs/M05A_ACCEPTANCE.md`, without new pass claims. No real maintenance or signing was performed for publication.

The visual identity is approachable and slightly playful, but system operations, warnings, and errors must remain accurate and professional.

## Current implementation

### Dashboard redesign — 2026-12-13

Diagnostics/History follow-up: both use a shared native-text Inspector with a heading, metadata, readable sections and source/code styling. Diagnostics provides wide group tabs/compact selector, state counts and automatic selection of attention findings; History shows aggregate cards, concise result rows, an automatic latest matching selection, a concise Results view and a Full report selector for recorded metadata/output. Failed/uncertain Results include bounded output excerpts; Full report and exports preserve the full retained record. Explicit empty/filter/error states replace bare tables. Compact inspector space is reserved to keep text readable. Full report exports and maintenance/simulation separation are unchanged. The flat mascot now also supplies all app/source/site ICO files, the website's visible logo and social image; these local assets require a new executable build/site deployment to appear in distributed copies.

The follow-up visual pass softens the palette toward sage, rasterizes rounded surfaces/rings/meters with antialiasing, and gives the native navigation/action buttons rounded image-backed surfaces with keyboard-focus edges. Inactive navigation icons use supporting-text color. The placeholder G / and circuit badge are replaced with a bundled transparent goblin illustration (`src/assets/goblin-emblem-v1.png`); `docs/VISUAL_ASSETS.md` records the built-in image-generation prompt and source. `build.bat` includes the asset directory. Headings, metric labels and the Quick Check banner use shorter copy. The focused visual suite covers all three themes, wide/compact layouts, a simulation and stable idle geometry.

The user authorized a full visual redesign after reviewing the functional release-polish UI. `src/dashboard.py` now composes the six existing views; `src/dashboard_widgets.py` provides rounded surfaces, sidebar navigation, static circuit artwork and a storage-usage ring. `maintenance_goblin.create_gui` delegates composition while retaining the existing engine, event queue, elevation, confirmations, simulation and persistence behavior. No framework migration or dependencies were added.

The default wide layout uses a persistent sidebar, large real metric cards, CPU/memory area charts, a two-column task grid and a session panel. At widths below 1160 pixels it switches to an icon rail, omits the decorative hero, and places the session action below the plan. The minimum window remains 760×660. Wide History/Diagnostics layouts place report details beside their lists; Diagnostics shows counts of actual finding states; Toolbox pairs larger icon rows with guidance and an explicit launch control. Existing Alt+1–6 and Ctrl+Tab navigation remain available.

An early preview exposed a width/wrapping feedback loop in the session panel, visible as duplicated/clipped controls and repeated repainting. Wide-panel wrap width is now independent of its previous allocation. A timed regression check covers stable idle width; actual CPU/memory histories still contain genuine observations and gaps only. Version remains 0.3.0. The existing executable predates this source redesign and all production acceptance gates remain open.

The application currently provides:

- A workflow-led Overview with live CPU, memory and storage usage bars, a task plan with original semantic icons, bulk selection controls, and a pinned primary action
- Shared slate/charcoal/daylight visual styles, keyboard tab navigation (Alt+1/2/3/4/5/6), and a persisted explicit theme selector
- Six individually selectable maintenance tasks executed sequentially in a worker thread
- Per-task queued, running, successful, failed, skipped, and indeterminate states
- Current-task/session timers, genuine percentages where supported, determinate overall progress, an Overview log tail, and a safe stop-after-current control
- CPU/memory Canvas sparklines with bounded in-memory histories; unavailable measurements leave gaps
- Optional static goblin state text and configurable activity motion that respects the Windows animation preference
- A Logs view with live command output and timestamped text-report export
- A History view with separate maintenance/simulation records, search, outcome filters, recorded-session aggregates, details, text/CSV export and confirmed deletion
- A dashboard link to the most recent recorded maintenance session
- A dedicated read-only Diagnostics snapshot with System, Hardware, Storage and Windows groups, manual refresh, sources/explanations, collection timestamps and local report export
- Overview profiles (Quick Check, Windows Repair, Storage Maintenance, Full Maintenance, Custom) and validated locally saved custom task selections
- A Windows Toolbox with nine native utilities/settings targets, contextual guidance, explicit launches and a restart warning for Memory Diagnostic; Diagnostics links select related Toolbox guidance
- A Settings view with Slate, Charcoal and Daylight themes, launch-at-sign-in control, and the local achievement Gallery
- Dashboard opens without elevation; SFC, DISM, CHKDSK, and optimization request administrator access on Run. Clear Temp and Disk Cleanup do not require application elevation.
- Elevated GUI handoff preserves the reviewed task selection and continues it after UAC approval without a second Run click; cancelled UAC starts no tasks. CLI/silent retain explicit maintenance invocation.
- Real GUI maintenance confirms the selected plan before elevation/execution; profile selection never starts it, and Quick Check collects diagnostics only
- A safe `--test` mode that simulates tasks without elevation, maintenance changes, or achievement writes
- Launch-at-sign-in opens the dashboard without maintenance; overlapping dashboard sessions are blocked
- Source-oriented CLI and silent modes with task filters and optional log export
- Local configuration, achievements, task logs, session history, and reports under `%APPDATA%\MaintenanceGoblin`

Tk widget updates from maintenance workers are routed through a queue and processed on the main UI thread.

## Maintenance tasks

| Dashboard label | Current operation | Behaviour |
| --- | --- | --- |
| SFC Scan | `sfc /scannow` | Checks and repairs protected Windows system files. |
| DISM Health Restore | `DISM /Online /Cleanup-Image /RestoreHealth` | Repairs the Windows component store. |
| Check Disk | `chkdsk <system drive>` | Read-only system-drive diagnostic; no `/f`, `/r`, or `/x`. |
| Clear Temp | Deletes available files below `%TEMP%` | Skips files that are locked or inaccessible. |
| Disk Cleanup | `cleanmgr` | Opens the built-in Windows Disk Cleanup tool. |
| Drive Optimization | `defrag <system drive> /O` | Lets Windows select the appropriate optimization for the media type. |

Commands resolve the Windows installation drive. DISM runs before SFC. Output streams to local logs; SFC/DISM percentages are shown when available, with elapsed time otherwise. Unknown localized results remain indeterminate. Cleanup rejects linked roots and skips reparse points, reporting deleted/skipped entries and file bytes removed.

## Data and network behaviour

Settings and achievements are stored in `%APPDATA%\MaintenanceGoblin\config`. Task logs are stored in `%APPDATA%\MaintenanceGoblin\logs`; GUI report exports use a user-chosen destination.

The asynchronous update checker queries `uxillary/maintenance-goblin`, compares SemVer precedence, and notifies only about newer releases. Links open the official GitHub Releases page; binaries are never downloaded or executed automatically. Network failures are quiet. Remote-log delivery has been removed; report exports remain local.

The released app should otherwise be described as having no telemetry or advertising.

## Packaging and releases

`build.bat` uses PyInstaller to create a one-file, windowed `dist\MaintenanceGoblin.exe` with `goblin.ico` and metadata from `versionfile.txt`.

`installer.nsi` can build `MaintenanceGoblinSetup.exe` after the standalone executable exists, but the installer is not built or published by the current GitHub Actions workflow.

Pushing a `v*` tag triggers `.github/workflows/release.yml`, which:

1. Runs the unit tests on Windows.
2. Builds `MaintenanceGoblin.exe`.
3. Requires signing credentials, signs and verifies the expected timestamped Authenticode signer, then creates `MaintenanceGoblin.exe.sha256`.
4. Re-verifies the downloaded artifact signature and checksum before creating or updating the matching GitHub Release.
5. Attaches the executable and checksum.

Existing published binaries and local development builds may be unsigned. Production publishing is blocked until signing credentials are configured and signature verification passes. No signing credentials are required for local builds/tests. The installer is not published. File metadata does not constitute code signing.

`app.manifest` requests asInvoker execution, Windows 10/11 compatibility, and PerMonitorV2 DPI awareness. Icons and version resources are embedded; bundled icons resolve from `_MEIPASS`. Visual DPI checks on Windows 10/11 remain manual.

## Versioning

Use Semantic Versioning. Keep the release version synchronized across:

- `pyproject.toml`
- `src/maintenance_goblin.py`
- `versionfile.txt` (numeric and string fields)
- `installer.nsi`
- the newest `CHANGELOG.md` entry

`tests/test_release_metadata.py` verifies this consistency.

## Safety and product boundaries

Do not add or claim:

- Registry cleaning
- RAM “boosting”
- Unsupported health or performance scores
- Aggressive process, service, or startup-item removal
- Destructive cleanup defaults
- Telemetry by default
- Advertising or bundled software

Prefer built-in Windows functionality, explicit descriptions, and read-only diagnostics. Long-running work must remain off the Tk main thread, and Tk widgets must only be updated on that thread.

## Architecture

The application is still centred on `src/maintenance_goblin.py`, supported by small modules for achievements, autostart, configuration, project serialization, live feedback, session history/reporting, and update checking. Refactor incrementally when it improves current work; do not perform a speculative rewrite.

`src/diagnostics.py` separates bounded Windows query transport, pure finding normalization and text export. `src/diagnostics_view.py` uses the existing event queue for worker completion; no Tk calls run on its worker.

`src/maintenance_profiles.py` validates built-in/saved task selections and performs atomic local persistence; `src/profiles_view.py` integrates plan controls. `src/windows_toolbox.py` defines fixed native launch targets and results; `src/toolbox_view.py` provides guidance and off-thread launch requests through the existing UI queue.

Resources must work both from source and from PyInstaller’s temporary bundle directory. Do not assume the executable directory is writable.

## Documentation and branding

Use “Maintenance Goblin” for the product name and `MaintenanceGoblin.exe` for the release binary. Keep wording concise, factual, and consistent with a safe Windows utility.

Legacy screenshots (predate M02A; retained as historical assets, not current UI evidence):

- `docs/img/ui1.png` — Overview dashboard
- `docs/img/ui2.png` — Logs view

Do not refer to an installer download, working automatic updates, code signing, or other planned behaviour as complete. Task outcomes interpret command output and exit codes; they do not independently verify repair.

## Future work

These are possible directions, not current features:

- Maintenance scheduling (not implemented)
- System tray integration
- Configurable target drives
- Code-signed releases
- Automated installer builds
- Further separation of UI and maintenance logic

Implement future work only when explicitly requested and document it only after it is functional and tested.

## Working in this repository

Before changing behaviour:

1. Inspect the current implementation and tests.
2. Preserve conservative maintenance defaults and reliable elevation.
3. Keep background work thread-safe.
4. Test affected functionality.
5. Update versioned documentation and metadata when behaviour changes.

Prioritise safety, correctness, release reliability, clear feedback, and maintainability over adding surface area.

## M02A visual implementation

`src/ui_visuals.py` contains the shared palettes and original MIT-licensed line icon artwork, rasterized locally at the display scale using the existing Pillow dependency of ttkbootstrap. PyInstaller includes this imported module automatically; the existing bundled goblin icon is retained. No remote assets or icon fonts are used. CPU and memory bars represent usage; storage represents used capacity with free bytes displayed. Theme choices persist during normal use; simulation applies themes without saving settings.

Real Tk regression checks exercise all themes at 1040×850 and 760×660, selection controls and simulated sessions. Multi-monitor DPI, Windows 10/11 acceptance, live UAC and successful production signing remain outstanding manual checks from M01.

## M02B live feedback

Release polish (2026-12-11): Overview hides the empty console until maintenance starts and shows Stop only while working. Compact header/card/action spacing keeps the first task selector visible at the minimum 760×660 size in all three themes; the plan continues to scroll. Completed output remains visible. Notebook page changes move focus out of hidden views, History/Toolbox links focus their destination row, and History refresh preserves keyboard row focus. Logs uses a native Save As dialog with a timestamped suggested name. Log, diagnostic and history exports share the same flushed, atomic local writer. Version remains 0.3.0; existing Windows acceptance and signing gates still apply.

System metrics are sampled independently every two seconds. CPU and memory charts retain at most 60 seconds (and 64 observations), with no invented history or interpolation across unavailable samples. CPU needs an initial baseline before showing a reading. Storage labels show used/free percentages and free, used and total GiB. Metrics remain genuine in simulation. No metric history is persisted.

Queued/running/successful/failed/skipped/indeterminate task states have text and symbols alongside color. A successful diagnostic command may still have findings: `TaskResult.attention` marks recognized CHKDSK problems and drives the completion attention state. Unknown results still require review. The Overview console shows a bounded tail while Logs retains complete output. Goblin states are static, optional, and driven by actual session events; there is no decorative companion animation. Activity motion can be disabled in Settings and is suppressed when Windows client-area animations are disabled.

Stop after current task never kills an operation: pending tasks are marked skipped when the current task returns. Closing during a run requests that same safe stop and defers closing until the current operation finishes. Sampling, event polling, session timers and tooltip callbacks are cancelled on window destruction; worker threads never update Tk directly. A long-running Windows tool may therefore delay closing. Explicit process termination by Windows is outside this guarantee.

M02B tests cover time/count bounds and missing data, diagnostics with findings, phase changes, safe stopping, console retention, timer cleanup, and simulated execution. Targeted desktop inspection verified live sparklines and simulated completion without real maintenance. Windows 10/11, assistive-technology, multi-monitor DPI, live UAC and successful production-signing acceptance remain outstanding.

## M03A maintenance history and reporting

Version 1 JSON session checkpoints live under `%APPDATA%\MaintenanceGoblin\history\maintenance` and `history\simulation`. Each session has a stable UUID, UTC timestamps, selected tasks, outcomes/findings, task and session durations, exit codes and measured cleanup statistics. GUI, CLI and silent runs share the recorder. Same-account elevated sessions use the same per-user store; a UAC switch to a different Windows account uses that account's own history. No privileged arbitrary-path handoff is introduced.

Records are checkpointed before/after each task, with streamed output checkpoints at most every five seconds. Writes use a same-directory temporary file, flush/fsync and atomic replacement, with a previous-valid `.bak` copy. A process lock and thread lock protect readers, writers, retention and deletion. Corrupt primary records recover from valid backups; malformed records are quarantined and surfaced in the view, while access-denied files stay unchanged. Unsupported future schema versions are preserved unchanged. Records use UUID filenames, so repeated checkpoints replace one session instead of duplicating it.

M03A hardening (2026-12-03) isolates per-record access failures so readable sessions remain visible; unreadable files stay unchanged. Reads and writes are capped at 16 MiB per record, and validation rejects malformed timestamps, invalid owners, duplicate selections, unfinished tasks in finished sessions and invalid result/statistic types. Backup-only sessions are recovered after interrupted restoration. Unsupported primary/backup versions cannot be replaced by a checkpoint. Chronological ordering and retention compare UTC instants rather than timestamp strings; active records remain exempt. Retention configuration is limited to 1–100 finished records per store.

On reading history, a running record whose owning process has ended becomes interrupted. A task without a recorded result becomes indeterminate; pending tasks become skipped. Unknown exit codes/end times/durations stay unavailable. A Windows tool may have continued after the app ended; history does not infer its eventual result. Safe stop-after-current sessions are partially completed. A successful command with diagnostic findings still requires attention.

Retention keeps the latest 100 finished sessions per store, with active records exempt; up to 100 orphaned corruption recovery copies are retained separately. Each task retains up to 32,768 characters per stdout/stderr stream, preserving the beginning and end and marking truncation. Output since the last checkpoint can be lost during a crash. Retained history is local plaintext, contains no telemetry, and is not tamper-proof. Exported files are not removed by history deletion or retention.

History (Alt+4) lists newest sessions first with local dates, states, durations and task counts. Search, outcome filtering and aggregates use valid records in the currently selected store. Details explain uncertainty/failure and highlight attention findings. Text export contains the selected report and retained logs; CSV exports the filtered sessions with one row per selected task and protects text cells from spreadsheet formula interpretation. Deleting one record or clearing a store requires confirmation; active sessions cannot be deleted. Simulation records never contribute to maintenance aggregates or the dashboard's last-maintenance summary.

Partial sessions use a distinct symbol/outcome instead of a successful-session mark. Empty filtered lists disable CSV export. A dashboard with unavailable records and no readable session reports unavailable history instead of claiming no maintenance was recorded. Reports include recorded task timestamps and CSV adds session/task finish fields; absent timestamps remain unavailable. Text and CSV exports flush/fsync a same-directory temporary file before atomic replacement. Deletion confirmations default to No, and recovery copies are deleted before primary records so an interrupted deletion cannot resurrect a removed session. The existing dashboard layout, theme palettes and elevation boundary are preserved.

M03A verification covers atomic-write failures, corrupted records, interrupted/partial sessions, periodic output checkpoints, duplicate prevention, retention, concurrent store instances, simulation isolation, filtering, aggregates, exports, deletion confirmation and all themes at compact size. A targeted simulated desktop check inspected the History details view. Windows 10/11 accessibility, multi-monitor DPI, live same-account UAC handoff and successful production-signing acceptance remain outstanding. No real maintenance or release was performed.

The hardening pass adds process-level concurrent writers; malformed/oversized/deeply nested records; access-denied isolation; backup-only/retryable recovery; future-version overwrite protection; timestamp-aware retention; active/corrupt-copy bounds; atomic export failure; deletion ordering; and real Tk coverage of attention, unavailable states, default-No clear confirmation and genuine dashboard/simulation separation. All 115 unit/regression tests pass, including 23 history/reporting tests. Version remains 0.3.0, with the completed M04A/M04B work in this checkout preserved. The next planned milestone remains M05 release acceptance, including all outstanding Windows and signing checks below.

## M04A system & storage diagnostics

Diagnostics (Alt+5) collects once on first opening and on explicit Refresh. No expensive diagnostic polling runs. Each of eleven fixed PowerShell queries has an eight-second process timeout, CIM operations also request a three-second timeout, and at most three queries run concurrently off the Tk thread. The UI shows collection/loading and last-collected time, disables overlapping refresh/export, and drops callbacks on close. No elevation, maintenance commands, recursive filesystem scans, update searches or external diagnostic services are introduced. All five Alt+number shortcuts use explicit key bindings (Tk otherwise interprets digit-only bindings as mouse buttons).

System reports Win32_OperatingSystem edition, version/build, architecture and uptime, plus available CurrentVersion feature version/build revision. Hardware uses Win32_Processor, Win32_PhysicalMemory module capacities and Win32_VideoController inventory. Storage uses Win32_LogicalDisk fixed drives with drive letters, including available label/filesystem/capacity. Less than 10% free has a contextual capacity warning; invalid/missing sizes remain unavailable. Folder-only mounted volumes, network and removable drives are outside this inventory. MSFT_PhysicalDisk independently reports media/bus (including NVMe), health and operational codes; no association to drive letters is guessed. A Windows-reported Healthy result is attributed and explicitly does not substitute for unavailable SMART/wear/self-test data.

Windows reads the component-servicing RebootPending and Windows Update RebootRequired keys, plus Session Manager pending-file-rename values, with partial permission failures preserved. It reports Defender mode and protection flags, signature timestamps, registered antivirus names (no undocumented productState interpretation), configured Windows Firewall profiles and IAutomaticUpdatesResults' recorded successful search/install timestamps. Indicators can be incomplete/stale, passive Defender is not treated as evidence of absent third-party protection, and configured firewall profiles may be inactive. Update timestamps are not a compliance verdict and installation timestamps may include partial failures.

Findings have Reported, Attention required, Unknown and Unavailable states with symbols, sources and explanations. A successful query never establishes overall health. Findings do not recommend/select tasks, write maintenance history or award achievements. Snapshots remain in memory; explicit local text export includes all groups, timestamps, source limits and unavailable reasons. Reports can identify volume labels/hardware and are not uploaded. Simulation retains real diagnostic data.

Verification includes mocked Windows collection, missing data, timeouts, multiple drives/adapters, permission failures, abnormal/unknown disk states, partial restart indicators, local export and failed writes; real Tk tests cover lazy off-thread collection, loading/manual refresh, no polling, group filtering, all themes at 1040×850 and 760×660, keyboard navigation, export and close-during-collection. A standard-user live read-only provider smoke check returned all sources; sandbox-restricted collection correctly surfaced unavailable providers. Targeted desktop inspection verified the snapshot interface. No real maintenance, release or production build was performed.

Outstanding Windows acceptance from M01–M03 remains required: Windows 10/11 and assistive-technology acceptance, multi-monitor/100–200% DPI, live UAC including same-account elevated history continuity, and successful production signing. Provider coverage across physical hardware, controllers, third-party antivirus products and managed Windows policies remains manual acceptance; mocks and this machine's snapshot do not establish universal coverage. These requirements are retained for M05 after the explicitly scoped M04B feature work.

## M04B maintenance profiles & Windows toolbox

This is the final planned feature milestone before M05 release acceptance. Version stays 0.3.0 across source, packaging metadata and changelog. No scheduling, new maintenance commands, dependencies, telemetry, release publication or tags are introduced.

Overview's existing scrolling plan now includes a profile selector, concise purpose/access/duration guidance, Profile details and Save custom controls. The primary action remains pinned outside the scroller. Full Maintenance preserves the existing all-six-task default; an elevated selected-task handoff opens as Custom with its selected tasks intact. Choosing any profile only changes selections. Manual checkbox/bulk changes switch to Custom, and choosing Custom keeps the current selection. Profile controls lock during maintenance and return to readonly selection afterward.

Quick Check clears maintenance selections and changes the primary action to Collect Quick Check. Only that explicit action refreshes existing Diagnostics; selecting the profile itself starts nothing. The Quick Check branch precedes maintenance confirmation, elevation, history and execution, and records no maintenance session. Editing its task checkboxes changes to Custom. Windows Repair selects DISM then SFC. Storage Maintenance selects read-only CHKDSK, Clear Temp, Disk Cleanup and Windows media-aware optimization. Full Maintenance selects all existing tasks. Repairs/cleanup keep their established effects, target-drive resolution, ordering, output interpretation and safe-stop behavior.

Real GUI maintenance presents a default-No plan confirmation with the current operations in execution order, access requirement, duration and modification guidance before the existing UAC/execution flow. Cancellation starts nothing. An accepted elevated handoff now continues that exact reviewed selection without a second Run click or confirmation. Continuation requires explicit handoff arguments, administrator rights and a matching allowlisted selection; ordinary startup, selected-task arguments alone and simulation start nothing automatically. No profile data or arbitrary path is passed to the elevated instance. Frozen replacement processes request independent PyInstaller extraction before the original exits. CLI/silent explicit invocation and same-account history storage are unchanged. Simulation skips real-maintenance confirmation and uses existing simulated execution/history.

Custom profiles are local version-1 JSON under `%APPDATA%\MaintenanceGoblin\config\profiles.json`. Only known, unique task names are accepted and reordered to the established task order. Names are 1–48 characters, profile count is capped at 20 and input reads at 64 KiB. Saving a selection requires at least one maintenance task; Quick Check already exists as a built-in. Same-name replacement requires confirmation. Same-directory temporary writes flush/fsync then replace atomically; failed writes retain the previous file. Corrupt, future, oversized or permission-denied files are left unchanged and surfaced in the plan; built-ins remain available and saving cannot overwrite unreadable data. Simulation can read profiles but blocks saves. No commands, arguments, executable paths or automatic execution settings are stored.

Toolbox (Alt+6) is a single semantic-icon list plus guidance and an explicit Open action. It opens Reliability Monitor (`perfmon.exe /rel`), Event Viewer (`mmc.exe eventvwr.msc`), Task Manager (`Taskmgr.exe`), Disk Management (`mmc.exe diskmgmt.msc`), Resource Monitor (`perfmon.exe /res`), Windows Update (`ms-settings:windowsupdate`), Storage Settings (`ms-settings:storagesense`), System Information (`msinfo32.exe`) and Windows Memory Diagnostic (`mdsched.exe`). Executables/snap-ins resolve to Windows System32 rather than PATH. ShellExecuteW uses only the normal open verb, preserving native manifest/security prompts; it never requests runas or operates within tools. Requests run off Tk's main thread. Missing tools/handlers, launch rejection and access failures have explicit messages; an accepted request never implies diagnostic completion or health.

Memory Diagnostic explains saving work, restart-now/next-restart options and interruption before a default-No confirmation. Windows retains the decision to run/schedule a test; the app only opens the native options. Simulation opens no external tools and does not display real restart confirmation. Diagnostics' related links select a relevant Toolbox row (including memory, updates and storage) for review, without launching it. Toolbox actions do not affect maintenance history or achievements.

Focused mocked tests cover built-in selection, Quick Check boundaries, custom edits/persistence/replacement, corrupt/future/oversized data, permissions/atomic failures, maintenance confirmation/UAC cancellation, DISM-before-SFC simulated execution, fixed tool targets, missing utilities/URI handlers, launch failures, restart acknowledgement and simulation isolation. Real Tk checks exercise all profiles/themes at 1040×850 and 760×660, plan/control access, keyboard navigation, related guidance and local-only behavior. Targeted simulated desktop inspection checks compact Overview and Toolbox without real utility launches or maintenance.

M05 must retain all outstanding acceptance/signing requirements: Windows 10/11 and assistive technologies; 100%, 150%, 200% and multi-monitor DPI; real native utility/URI launches, policy restrictions and native prompts; provider coverage; live same-account UAC handoff and elevated history continuity (including selected-profile tasks); source/frozen packaging; and configured production signing with timestamp/signer/checksum verification. No real restart, maintenance, native utility launch, production build, signing or release has been performed for M04B. Mocked launch checks do not replace this acceptance.

## M05A final Windows acceptance & release readiness

The single acceptance record is [docs/M05A_ACCEPTANCE.md](docs/M05A_ACCEPTANCE.md), dated 2026-12-03. It identifies the locally built unsigned v0.3.0 artifact/checksum, packaged six-view simulation smoke check, startup/resource observation, 122 passing regressions, resolved release-tooling/test-fixture defects, environmental blocks and exact remaining owner steps. M01–M04B application functionality and v0.3.0 metadata are unchanged. Signing now rejects mismatched PFX identities and existing signer certificates before import; CI requires its tag to match the project version. Real Tk test fixtures collect destroyed interpreter cycles on their creating thread after a reproducible worker-GC crash.

Release verdict is NO-GO: UIA exposed unnamed application panes; screen-reader acceptance, actual Windows 10/11/DPI/UAC/elevated-history/provider coverage, clean-machine testing, online dependency audit, Defender disposition and trusted production signing remain outstanding. No real maintenance, restart, credential/store change, signing, release tag or publication was performed. The record supersedes any inference that prior mocked or source-only checks establish final Windows acceptance; those checks remain valid within their stated limits.

### M05A.1 release blocker resolution

The same acceptance record now distinguishes resolved checks from remaining gates. Online auditing outside the sandbox found old local pip advisories; the build tool is now pinned/updated to 26.2, and the final installed-environment audit reports no known vulnerabilities across 37 packages. CI audits runtime and build dependencies. Pip is not bundled. Defender custom scans without remediation found no threats in the baseline and final rebuilt executable; local read-only diagnostics returned findings from every group without unavailable sources. These local results do not certify other engines, hardware, policies or signed bytes.

Tk/Tcl is 8.6.15. Stock ttk and ttkbootstrap use TkChild native windows; upstream TIP 733 assigns native accessibility work to Tk 9.1. `src/ui_accessibility.py` publishes best-effort own-window names on the Tk thread and fixes keyboard traversal/copying of read-only output. Alt navigation transfers focus to the selected notebook; plan focus order matches the visible profile-first order. Four added tests cover naming without changing values, keyboard traversal/selection, all themes and failure fallbacks; all 126 regressions pass. HWND names were verified with native GetWindowText, but do not supply roles, live states or UIA patterns. The UIA inspection service failed after one reset; no further retries or screen-reader compatibility claim. No new dependencies, features, framework or visual redesign were introduced.

Version stays 0.3.0 and distribution stays one-file. The updated acceptance record identifies the new unsigned artifact/checksum, one-directory trade-offs, upstream elevated-one-file extraction warning and PFX-only signing limits for hardware/cloud providers. Fail-closed signing remains unchanged. Narrator/NVDA, actual UAC/elevated-history continuity, DPI/multi-monitor, clean Windows 10/11 and trusted signing still block release. Same-host owner steps are separated from checks needing clean VMs/another OS/display setup. Provider integration or format changes require owner approval; no credentials, signing, maintenance, restarts or publication were performed.

### Redesign test build and website publication — 2026-12-14

The current redesign is packaged in `dist/MaintenanceGoblin.exe` as an unsigned local v0.3.0 test build. All 130 tests and a frozen six-task simulation/export passed; the simulation used isolated application data. Artifact identity and remaining acceptance are recorded in `docs/M05A_ACCEPTANCE.md`. The app was opened in simulation mode for owner testing. Website branding alone was published to `main` in commit `b654a80530f6e8d4cacfb637e7b56c7ce6c39500`; GitHub Pages succeeded and the live HTML, CSS, mascot and favicon matched this checkout. Application changes remain on the local redesign branch; no public application release was created.

The subsequent wordmark/icon build supersedes that artifact: SHA256 `72022e5427cc655cd252aad0e0868d1d2ef1eecdbba941e977eb6e5478ef4a94`, 22,264,973 bytes, still unsigned v0.3.0. Corrected startup mocks prevent test-only blank windows after introducing `GoblinWindow`; 30 focused checks pass, and the rebuilt executable passed six simulated tasks/export. Fresh desktop inspection shows one dashboard window. The full GUI suite was not repeated after correcting its two startup-test failures. Site-only commit `7d85e0b3cf5dbf0fbae949471ef70f9fc72c32a3` adds the balanced wordmark, fresh simulation screenshots, repair/cleanup guides and sitemap entries. Preview labelling preserves the public v0.2.0 download boundary.

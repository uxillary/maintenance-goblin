# Changelog

## [0.3.1] - 2026-12-19

- Added live CPU, memory and storage dials, clearer history and diagnostic counts, and a visual summary of the selected maintenance tasks.
- Made full task cards selectable. Quick Check shortcuts preserve the current plan. Editing a finished plan clears the previous run’s indicators while keeping its logs and history.
- Kept Stop after current task in the primary action area during a run. Small windows temporarily hide the usage cards to keep task progress and controls visible.

## [0.3.0] - 2026-12-14
Owner-approved unsigned release; outstanding Windows/accessibility acceptance is recorded in `docs/M05A_ACCEPTANCE.md`. Automated production signing remains fail-closed.

### Added
- M03A local maintenance/simulation history with versioned session checkpoints, reports, filtered CSV export, recorded-activity statistics and a last-maintenance dashboard link.
- M04A Diagnostics view (Alt+5) with manually refreshed, read-only System, Hardware, Storage and Windows findings, collection timestamps and local text-report export.
- Windows version/edition/build/architecture, uptime, installed hardware, fixed-drive capacities, provider-reported disk characteristics/status, restart indicators, security information and recorded Windows Update timestamps.
- Explicit unavailable, unknown and attention-required states with sources and contextual explanations; bounded background queries require no elevation.
- M04B maintenance profiles in Overview: Quick Check uses existing read-only diagnostics; Windows Repair, Storage Maintenance and Full Maintenance select existing operations; Custom selections can be saved locally with validation and atomic writes.
- Toolbox (Alt+6) with nine native Windows utilities/settings pages, semantic icons, contextual guidance, restart confirmation for Memory Diagnostic, and related links from Diagnostics.

### Changed
- Refined Diagnostics and History with readable inspector panels, concise result labels, quieter tables and empty states. Diagnostics uses group tabs on wide windows and prioritizes findings needing review; History opens the latest matching session with concise Results and a separate Full report view for technical details and retained output. Existing full exports and confirmations remain intact. The flat mascot now supplies app/build/source icons and website branding, favicon and social-image references.
- Refined the dashboard with softer sage accents, smoother rounded surfaces and native-button backgrounds, quieter navigation icons, cleaner metric meters/ring and shorter copy. Added a locally bundled, transparent goblin illustration for the sidebar and Quick Check card; its provenance/prompt is recorded in `docs/VISUAL_ASSETS.md`.
- Rebuilt the desktop experience around a graphite-and-lime dashboard: persistent sidebar navigation, rounded metric surfaces, measured storage ring, CPU/memory area charts, two-column task cards, and a dedicated session panel. Compact windows use an icon rail and a bottom action area. Logs, Settings, History, Diagnostics and Toolbox share the new visual system; wide report views put detail alongside their lists. Maintenance commands, confirmations and simulation boundaries are unchanged.
- M03A reports include task timestamps; text/CSV exports now replace files atomically. Partial sessions use a distinct outcome and symbol, empty filters disable CSV export, and history deletion confirmations default to No.
- Real GUI maintenance reviews the selected plan before elevation/execution; profile selection never starts work. Simulation never saves profiles or opens external Toolbox utilities.
- Profiles and task controls share the existing plan scroller to keep Run reachable at compact sizes. Version remains 0.3.0 for M05 acceptance.

### Fixed
- Continue the exact reviewed maintenance plan after UAC approval without a second Run click; cancellation preserves the selection and starts nothing. Give packaged replacement processes independent temporary files.
- Hide background command consoles while retaining captured output, and keep the dashboard hidden until its initial layout is ready.
- Replace broken session outlines and terminal-style progress previews with a single rounded session border and graphical activity feedback. Improve task checkbox alignment, focus/selection visibility and icons across themes; retain raw command output in Full logs and reports.
- Compact Overview keeps the first task selector visible at 760×660 in all three themes by tightening spacing and hiding the empty activity console and inactive Stop control before a run. Activity output remains available after completion.
- Release polish: choose the Logs report destination with a native save dialog; preserve existing log and diagnostic reports if an export fails. Keep keyboard focus in the visible view after navigation, focus linked History/Toolbox rows, and retain the selected history row for keyboard navigation after refresh. Correct the source Python requirement and documentation link.
- M05A.1: improve read-only report keyboard traversal/copying, profile focus order and focus transfer between views; publish best-effort Windows control names without claiming screen-reader compatibility. Update/pin the vulnerable local pip build tool and audit runtime plus build dependencies in CI. Version remains 0.3.0; distribution/signing format and release gates are unchanged.
- M05A release readiness: reject tags that differ from the project version and preflight signing imports to protect existing owner certificates. Collect destroyed Tk test interpreters on the main thread to prevent worker-GC suite crashes. Outstanding Windows/security/signing acceptance is recorded separately from the owner-approved unsigned publication.
- Isolated unreadable/corrupt history records, bounded record reads/writes, recovered backup-only sessions after interrupted restoration, and preserved unsupported future formats during checkpoint writes.
- Ordered history/retention by actual timestamps and removed recovery copies before primary records to prevent interrupted deletions from resurrecting sessions.
- Alt+number navigation now uses explicit Tk key bindings for all views.

## [0.2.0] - 2026-08-23
### Added
- Responsive maintenance dashboard with CPU, memory, and storage cards.
- Selectable per-task rows with queued, running, completed, and skipped states.
- Dedicated Overview, Logs, and Settings views.
- Per-task duration guidance, elapsed-time feedback, and a session timer.
- Custom application icon and Windows executable version metadata.
- SHA-256 checksums for automated GitHub release builds.

### Changed
- Made Run Maintenance the primary action and moved theme, startup, and Gallery controls into Settings.
- Improved dark-theme readability with theme-aware, higher-contrast supporting text.
- Updated test mode so simulated maintenance does not require administrator elevation.
- Updated the tag-triggered release workflow to run the full test suite and attach the standalone executable and checksum.

### Fixed
- Routed background maintenance updates through the Tk main thread to prevent unsafe widget access.
- Prevented CLI logging from crashing on Windows consoles that cannot encode Unicode status symbols.
- Improved dashboard resizing, task-list scrolling, and clean Ctrl+C shutdown for console-launched test runs.

## [0.1.2] - 2025-08-12
### Changed
- Refreshed documentation, license, and dependencies for the initial GitHub release.

## [0.1.1] - 2025-08-11
### Fixed
- Ensure elevated relaunch no longer passes the executable path as a parameter, allowing the GUI to open correctly.

## [0.1.0] - 2025-08-11
### Added
- First public release: GUI with Run All, SFC, DISM, Temp cleanup, Disk Cleanup, Defrag
- Live logs + progress, admin elevation, basic settings

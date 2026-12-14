# Maintenance Goblin

Maintenance Goblin is a Windows 10/11 desktop utility for running legitimate built-in maintenance tools from one clear dashboard. It uses conservative defaults and explains what it runs instead of making “PC optimizer” claims.

The Overview is a visual dashboard with live CPU/memory charts, a measured storage ring, selectable task cards and a dedicated session panel. A persistent sidebar connects your maintenance plan, diagnostics, toolbox, history, logs and settings. Compact windows use an icon rail and keep the action below the scrolling plan.

## Features

- Live CPU, memory, and system-drive statistics
- Selectable maintenance plan with per-task outcomes, elapsed time, duration guidance, and overall progress
- System File Checker (`sfc /scannow`)
- Windows image repair (`DISM /Online /Cleanup-Image /RestoreHealth`)
- Read-only system-drive check (`chkdsk <system drive>`)
- Temporary-file cleanup that skips files Windows will not release
- Windows Disk Cleanup (`cleanmgr`)
- Drive-aware Windows optimization (`defrag <system drive> /O`)
- Dedicated Logs view with text-report export
- Local maintenance History with search, session reports, CSV export and separate simulation records
- Read-only System & Storage Diagnostics with manual refresh, Windows-reported findings and local report export
- Quick Check, Windows Repair, Storage Maintenance, Full Maintenance and locally saved custom profiles
- Windows Toolbox with guided access to nine built-in utilities and settings pages
- Slate, Charcoal and Daylight themes with a saved explicit selector, optional launch at sign-in, and local achievements
- Safe simulation mode for development and demonstrations

The dashboard opens without administrator access. SFC, DISM, CHKDSK, and drive optimization request elevation when selected maintenance starts. After you confirm the plan and approve UAC, the dashboard reopens with administrator access and starts that exact plan automatically; no second Run click is needed. Cancelling either prompt starts no tasks. Maintenance Goblin does not include a registry cleaner, telemetry by default, advertising, or bundled software.

## Download

Download `MaintenanceGoblin.exe` and its `.sha256` checksum from the [latest GitHub release](https://github.com/uxillary/maintenance-goblin/releases/latest).

**v0.3.0 is an owner-approved unsigned release.** Windows may show an unknown-publisher or SmartScreen warning. The automated production workflow still requires a valid timestamped signature; this release is an explicitly approved manual exception. Download only from the official release and compare its SHA-256 hash before running it:

```powershell
Get-FileHash .\MaintenanceGoblin.exe -Algorithm SHA256
```

## Run from source

Python 3.11 or newer is required. Run these commands from the repository root on Windows:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe .\src\maintenance_goblin.py --test
```

`--test` simulates every task without elevation or Windows maintenance changes. It records sessions only in the separate simulation history. Omit it only when you intend to run the real Windows maintenance commands.

Task results distinguish successful, failed, skipped, and indeterminate outcomes. Logs include command output, errors, and exit codes. An indeterminate result means the tool's output did not confirm what happened; inspect the log before assuming a repair succeeded. Disk Cleanup does not report whether cleanup finished, so its result is indeterminate after the tool exits. Achievements count only successful tasks.

## Command-line options

The source entry point also supports `--cli`, `--silent`, `--run-all`, `--sfc-only`, `--cleanup-only`, and `--export-log PATH`. Real CLI and silent runs require administrator access. The published executable is built as a windowed application, so these options are primarily intended for source-based development and testing.

## Tests and build

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pip install pyinstaller
.\build.bat
```

The build script creates `dist\MaintenanceGoblin.exe` as a one-file, windowed executable with the project icon and Windows version metadata.

An NSIS definition is available in `installer.nsi`, but the automated release workflow currently publishes the standalone executable and checksum—not `MaintenanceGoblinSetup.exe`.

## Project information

- [Documentation](docs/index.html)
- [Windows maintenance guides](https://uxillary.github.io/maintenance-goblin/guides/) — troubleshooting, system-file repair, cleanup and drive checks.
- [Changelog](CHANGELOG.md)
- [Contributing](CONTRIBUTING.md)
- [Code of Conduct](CODE_OF_CONDUCT.md)
- [MIT License](LICENSE)

Commands stream stdout and stderr to local logs. SFC/DISM percentages appear when available; unknown localized results remain indeterminate. DISM precedes SFC. The Windows system drive is resolved automatically. Temporary cleanup skips reparse points and inaccessible entries and reports file bytes removed. Simulation does not award real achievements. Launch-at-sign-in opens the dashboard without running maintenance.

## Release trust

Local `build.bat` builds require no signing credentials. Production tag builds require repository secrets `SIGNING_PFX_BASE64` and `SIGNING_PFX_PASSWORD`, plus repository variable `SIGNING_THUMBPRINT` for the expected trusted code-signing certificate. Missing credentials, an invalid signature, a signer mismatch, or a missing timestamp blocks publishing. No certificates are generated by the project. Protect signing secrets and production tags; a hardware/cloud signing provider may require a future integration rather than PFX export.

The tag must match `v` plus the project version. Signing requires a PFX with exactly the expected signing certificate and a clean disposable runner; it refuses to import over an existing signer certificate. v0.3.0 was manually published with explicit owner approval to distribute the exact tested unsigned executable; the signing scripts and automated workflow were not weakened. See the [M05A acceptance record](docs/M05A_ACCEPTANCE.md) for artifact identity, verification results and outstanding Windows checks. Publication does not establish trusted signing or complete Windows acceptance.

M05A.1 adds keyboard traversal and best-effort Windows control names; Tk 8.6 screen-reader roles/states remain unverified. Current local dependency auditing and Defender scans passed within the scope recorded there. One-file distribution and PFX-only signing remain unchanged; hardware/cloud signing and any packaging change require an approved integration. CI audits both runtime and build dependencies; the build requirements pin the audited pip tool.

The workflow publishes only `MaintenanceGoblin.exe` and its SHA-256 checksum, not the NSIS installer. Verify the Digital Signatures tab in Windows file properties, or run `Get-AuthenticodeSignature .\MaintenanceGoblin.exe`. Publisher identity comes from the signing certificate; CompanyName is descriptive metadata. See [Microsoft Authenticode verification](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.security/get-authenticodesignature).

Update notifications link to official GitHub Releases for manual downloads. Nothing is downloaded or executed automatically; offline checks fail quietly. The manifest enables Windows 10/11 compatibility and PerMonitorV2 DPI awareness. Validate layout at 100%, 150%, and 200% and across monitors before a production release.

## Dashboard controls

Choose a profile, or use Select all / Deselect all and individual task checkboxes to build a plan, then Run selected tasks. Real GUI maintenance asks you to confirm the selected operations before the existing elevation flow. The action area stays below the scrolling plan at compact window sizes; scroll the plan to reach profile controls and tasks. Usage bars show genuine CPU, memory and used storage percentages; they are not health scores. Actual SFC/DISM progress is used when available; other operations retain elapsed time and indeterminate activity.

Use Alt+1/2/3/4/5/6 or Ctrl+Tab to navigate Overview, Logs, Settings, History, Diagnostics and Toolbox. Changing views moves keyboard focus out of hidden content; report and Toolbox links focus their destination list. Tab reaches selection and action controls; focusing a plan control scrolls it into view. Logs use a monospaced reading surface; Ctrl+A selects output for copying and Export report lets you choose a local text file. Log, history and diagnostic exports replace files atomically after flushing, preserving an existing report if writing fails. Theme changes persist in normal use; simulation does not save them. Original line icons are covered by the repository MIT license and render locally without downloads.

## Live feedback and safe stopping

CPU and memory sparklines show up to one minute of genuine observations, sampled every two seconds. They build history as the app runs; missing measurements leave gaps. Storage reports used/free percentages and capacity in GiB. Simulation changes only maintenance activity; its system metrics remain real.

Overview shows a compact live activity console with a Full logs link once maintenance starts. The empty console and inactive Stop control stay hidden before a run, leaving more room for the plan at compact sizes. Tasks use a two-column card grid, with native checkboxes and outcome symbols/text. A successful scan can still have findings; completion highlights results needing review rather than claiming the PC is healthy. Hover a task title, or focus its checkbox, for context about its operation and permissions. Diagnostics' count cards describe findings in the snapshot, not a health score. On wide windows, History and Diagnostics show report details beside the list; Toolbox pairs a utility list with a guidance panel and explicit Open control.

Stop after current task lets the current Windows operation finish normally and skips pending tasks. Closing during maintenance requests the same safe stop, so a long operation may delay closing. No Windows repair operation is forcibly terminated by this control.

Settings can hide the static goblin status and disable activity-indicator motion. Windows' client-area animation preference is also respected. These preferences are saved only in normal mode. Metric histories stay in memory and sampling stops on close.

## Maintenance history

History (Alt+4) records GUI, CLI and silent sessions locally, newest first. Choose Maintenance or Simulation, search task names/messages or dates, and filter outcomes. Select a session to inspect results, findings, durations, exit codes, measured cleanup statistics and retained output. The dashboard links to the latest genuine maintenance report. Statistics describe recorded activity and do not score PC health.

History uses versioned, atomic JSON checkpoints under `%APPDATA%\MaintenanceGoblin\history`. It retains 100 finished sessions per store, previous valid checkpoints, and bounded corruption recovery copies. Same-account elevated and normal launches share history; switching Windows accounts during UAC uses the other account's store. Interrupted sessions are recovered when history is read again. Unknown final results and timings remain unavailable; Windows tools might continue after an app crash.

Unreadable or malformed individual records show a warning while readable sessions remain available. Reads are capped at 16 MiB per record; invalid timestamps, task selections and result types are rejected. Recovery can resume from a backup even if restoring the primary was interrupted. Unsupported future formats remain unchanged. Partial sessions have a distinct symbol and outcome, and session ordering uses actual timestamps across time zones.

Text reports export one session with retained logs. CSV exports the current filtered history, one row per selected task. Logs in history are limited to 32,768 characters per stream per task, with marked omissions; periodic live checkpoints occur every five seconds when output arrives. Records are local plaintext and may contain file paths from Windows tool output. Nothing is uploaded. Simulation data is stored separately and excluded from genuine maintenance statistics.

Both exports include recorded task start/finish times; CSV also includes session end times. Unrecorded times remain unavailable. Export writes replace the chosen file atomically after flushing, so an unsuccessful write preserves an existing report. CSV text cells are protected from spreadsheet formula interpretation. Export filtered CSV is disabled when no sessions match.

Delete session and Clear history require confirmation (default No) and cannot remove active sessions. Recovery copies are removed before the primary record to prevent an interrupted deletion from restoring a deleted session. Previously exported reports remain untouched. History read/write failures are reported without claiming maintenance failed or hiding successful task results. Existing Windows acceptance and production-signing requirements still apply.

## System & storage diagnostics

Diagnostics (Alt+5) collects a snapshot on first opening. Refresh explicitly collects another; returning to the view does not poll. System, Hardware, Storage and Windows groups list findings with text/symbol states. Select a row to read the full value, source and explanation. The collection time is displayed; an older snapshot may no longer describe the current state. Export report saves all groups to a chosen local text file, including unavailable results and their reasons.

- System: Windows edition, kernel and feature versions, build/revision, architecture and time since the kernel last booted. Fast Startup can preserve that session.
- Hardware: Windows-reported processors, installed memory module capacity and graphics adapters/drivers.
- Storage: local fixed drives with drive letters, labels, filesystems and used/free/total GiB. Less than 10% free is a capacity warning, not a disk-failure verdict. Locked/inaccessible capacity remains unavailable. Physical disks are listed separately with reported HDD/SSD media, bus type (including NVMe), health and operational status; volume-to-disk mapping is not inferred. Network/removable drives and volumes mounted only in folders are outside this inventory.
- Windows: component-servicing, Windows Update and pending-file-rename restart indicators; Defender mode/protection/signature timestamps; registered antivirus names; configured Windows Firewall profiles; and Automatic Updates' last successful search/installation timestamps. No update search, download, installation or repair starts. Installation timestamps can coexist with partial failures and do not establish update compliance.

Reported means Windows supplied a value, not that the PC passed a health test. Unknown means available data does not establish the status. Unavailable includes missing providers, permissions and timeouts; opening Diagnostics never asks for administrator access. Attention required identifies a specific condition and explains its limits. Restart indicators may be stale or incomplete; antivirus registration alone does not prove active protection. Disabled Defender may be expected with another antivirus, and a firewall profile may not be the current network profile. Review Windows Security for authoritative protection details.

Physical-disk health is attributed to the Windows storage provider. SMART attributes, wear and self-test results are unavailable here; missing SMART data never implies a healthy disk. Controller, virtual disk and provider limitations can hide media or status. No entire-drive scans or recursive file enumeration run. Diagnostic findings do not select maintenance tasks, award achievements or enter maintenance history.

Queries use built-in Windows PowerShell/CIM, read-only registry access and the Windows Update results API. Up to three queries run off the UI thread, each with an eight-second process timeout (eleven queries; about 32 seconds of query time in the worst case, plus process overhead). There is no recurring diagnostic polling or external diagnostic service. Closing drops UI callbacks; in-flight bounded queries may finish during shutdown. Simulation still shows real diagnostic information. Snapshots stay in memory until refreshed/closed; exports are local plaintext and can include identifying volume labels and hardware names. Review before sharing.

## Maintenance profiles

Profiles set a plan; choosing one never runs anything. The existing default remains all six tasks (Full Maintenance). Profile details explains the purpose, operations in execution order, elevation and approximate duration. The actual checkbox selection is reviewed again before real GUI maintenance starts. UAC cancellation preserves the selection; approving the elevated handoff continues that reviewed plan automatically. CLI/silent behavior is unchanged.

| Profile | Selected operations | Access and approximate duration |
| --- | --- | --- |
| Quick Check | Existing read-only System, Hardware, Storage and Windows diagnostics | No elevation; usually under 35 seconds, with bounded provider timeouts |
| Windows Repair | DISM Health Restore, then SFC Scan | Administrator access on Run; roughly 10–35 minutes |
| Storage Maintenance | Read-only Check Disk, Clear Temp, Disk Cleanup, Drive Optimization | Administrator access on Run; duration varies, especially with Disk Cleanup and drive type |
| Full Maintenance | All six existing tasks, with DISM before SFC | Administrator access on Run; roughly 15–40+ minutes |
| Custom / Saved | Your checked existing tasks, always in the established order | Depends on selection; displayed in the profile details and plan summary |

Collect Quick Check explicitly refreshes Diagnostics without executing repairs, cleanup or maintenance history recording. Editing task checkboxes or using Select all / Deselect all switches the plan to Custom, including after Quick Check. Selecting Custom keeps the current checkboxes. Repairs/cleanup remain potentially modifying operations; profile names do not change what the existing commands do. Duration guidance is approximate and Disk Cleanup may wait for choices in Windows.

Save custom stores at least one selected maintenance task under a local name; replacing an existing name requires confirmation. Saved entries appear as `Saved: <name>`. `%APPDATA%\MaintenanceGoblin\config\profiles.json` uses versioned JSON and atomic replacement, with at most 20 profiles and 48 characters per name. Only known task names are accepted; commands, arguments and executable paths cannot be supplied by a profile. Corrupt, unsupported, oversized or inaccessible data is reported and left unchanged; built-in profiles remain usable. Saving is blocked until unreadable data is resolved. Simulation can read saved profiles but never writes them. Profiles do not schedule maintenance or change launch-at-sign-in behavior.

## Windows toolbox

Toolbox (Alt+6) lists Reliability Monitor, Event Viewer, Task Manager, Disk Management, Resource Monitor, Windows Update settings, Storage Settings, System Information and Windows Memory Diagnostic. Select a utility to read its purpose and guidance, then explicitly choose Open selected tool. Diagnostics offers related Toolbox links that select guidance without launching anything. Missing utilities, disabled URI handlers, access restrictions and launch errors are surfaced locally.

The launcher uses fixed Windows System32 executables, MMC snap-ins, and `ms-settings:windowsupdate` / `ms-settings:storagesense` URIs. It uses the normal Windows open action, retains native security prompts, and performs no operations inside utilities. Opening requested means only that Windows accepted the launch request; it does not prove the utility completed a diagnostic or the PC is healthy. Utilities can expose modifying controls, and Windows retains its normal update activity when Settings opens.

Memory Diagnostic requires a restart warning and confirmation before its Windows options open. Save work first; choosing to test in Windows may restart now or arrange a test for the next restart. Maintenance Goblin never makes that choice or schedules the test. Simulation displays what would open and launches no external utilities, including Memory Diagnostic. Toolbox actions do not enter maintenance history or award achievements.

M04B is the final planned feature milestone. M05 remains Windows 10/11 release acceptance: accessibility, 100–200% and multi-monitor DPI, native utility/URI availability and UAC behavior, same-account elevated history continuity, packaging and production signature verification. Version remains 0.3.0; no release is implied by implementation or mocked tests.

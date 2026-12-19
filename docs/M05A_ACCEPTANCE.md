# M05A / M05A.1 — Windows release acceptance

## v0.3.1 HUD release — 2026-12-19

The owner explicitly authorized unsigned publication for this build. The signed release workflow still requires a trusted timestamped signature. The Windows x64 executable is 22,277,004 bytes, with version metadata 0.3.1.

    b7942f07e4866d69a3e420124bca61fe46b9abcf187b6f87caceaab660c500d3  MaintenanceGoblin.exe

All 138 automated tests passed. The local dependency audit reported no known vulnerabilities, `pip check` passed, and a Defender scan of this executable reported no threats. The packaged GUI opened and closed in simulation mode. The packaged CLI completed all six simulated tasks, exported a log and wrote only simulation history to isolated application data.

The [tag workflow](https://github.com/uxillary/maintenance-goblin/actions/runs/50430100920) passed its dependency audit and failed during tests. Its Python 3.11 Windows Tk rejected the X11-only `ISO_Left_Tab` binding when constructing report views. The published executable bundles the locally tested Python 3.13/Tk runtime. The follow-up source fix limits that binding to X11 and keeps Shift+Tab on Windows. Five focused tests passed after the source fix. A separate probe reproduced the original error on Windows Tk 8.6.12 and confirmed that the fixed report bindings register there. The public tag and executable still identify the original tested build.

Manual Narrator, mixed-DPI, clean Windows 10/11 and live UAC acceptance remain open. The checks above did not run real maintenance.

## Earlier v0.3.0 evidence

Updated 2026-12-14. **v0.3.0; feature freeze maintained.** Earlier milestone evidence is retained below. The owner explicitly approved unsigned publication after reviewing the signing choice; this does not convert unverified acceptance checks into passes. No framework migration, distribution-format change, real maintenance, restart, credential change or signing was performed during release preparation.

## Owner-approved unsigned release — 2026-12-14

The owner approved release after local testing, then explicitly answered “publish please” to the unsigned-versus-signing choice. [v0.3.0](https://github.com/uxillary/maintenance-goblin/releases/tag/v0.3.0) distributes the exact tested executable below and its checksum as a manual, version-specific exception. Repository signing secret/variable names were checked: none are configured. Signing scripts and the automated production workflow remain fail-closed for future builds. The website/download metadata now identifies v0.3.0 and discloses the unsigned build. Previously unverified accessibility, DPI and clean-machine coverage remains unverified; publication is an owner decision, not a technical acceptance pass.

Release preparation reused the 134-test baseline and 42 focused regressions; three release-metadata checks also passed. The GitHub draft's executable and checksum asset digests matched the local tested files before publication. Artifact identity is unchanged; no rebuild or signing was performed for publication.

Publication verified: v0.3.0 is the latest public release, tag/source commit `4ed861d576f4cdcf347af0a754adfd793b9e7cd2`; both public downloads matched the tested local bytes. GitHub Pages built that main commit, and the live homepage matched local HTML with v0.3.0 executable/checksum links and the unsigned notice. The automatic [tag workflow](https://github.com/uxillary/maintenance-goblin/actions/runs/49237938745) stopped during audit: the Python 3.11 runner supplied setuptools 65.5.0 with nine advisory entries. Tests/build/signing were skipped in that run; no CI pass is claimed. The tested/published local build used setuptools 84.2.1. Future builds now pin that same version instead of inheriting the runner's vulnerable default; one fresh local online audit found no known package vulnerabilities and pip check passed. The release assets and tag remain unchanged; the existing run was not repeatedly retried.

## UAC handoff follow-up — 2026-12-14

Owner observation confirmed that the elevated dashboard reopened but required a second Run click. The reviewed, allowlisted selection now continues once after UAC approval, with no second Run/plan confirmation. Cancellation starts nothing. Startup, simulation and selection arguments alone never trigger continuation; missing elevation or a changed selection fails closed. The one-file handoff also requests independent extraction using [PyInstaller's restart protocol](https://pyinstaller.org/en/stable/common-issues-and-pitfalls.html#using-sys-executable-to-spawn-subprocesses-that-outlive-the-application-process-implementing-application-restart).

Current unsigned v0.3.0 candidate: `dist/uac-fix/MaintenanceGoblin.exe`, **22,270,190 bytes**, SHA-256 `76d1a5dfb7418827e6e79088ab464743e719d7156017bb4c976d78427e59f975`; matching checksum alongside. **42 focused startup, trust, profiles and security/acceptance tests passed**, reusing the preceding 134-test baseline. All maintenance calls in the continuation test were mocked. The frozen executable completed six simulated tasks/export with isolated APPDATA and only simulation history. Defender custom scan without remediation returned exit 0, no threats; the initial forward-slash path invocation failed, and the resolved native Windows path succeeded. No real maintenance, signing or publication was performed. Live UAC continuation awaits an explicitly authorized owner maintenance run; other acceptance/signing requirements remain open.

## Local redesign test build — 2026-12-14

Owner-assisted accessibility/UAC session started against the checksum-matching wordmark/icon artifact below. The packaged app was opened with --test; fresh UIA inspection confirmed “Simulation only. No changes.” and “Standard user”. Names including “Maintenance profile” and “Select SFC Scan” are now exposed, but actionable controls still report as panes rather than semantic controls. Narrator announcements, checkbox-state feedback and live UAC checks await owner observations; no task was started and no accessibility/UAC pass is claimed.

Rebuilt `dist/MaintenanceGoblin.exe` from the current redesign checkout using Python 3.13.1 and PyInstaller 6.22.3. This unsigned v0.3.0 test artifact is 22,263,366 bytes, SHA256 `6456f7b4c6a163d61b931b1b9d427dea622fe4e8e07f560825e753aec33a1801`; its checksum file is alongside the executable. Older artifact hashes and scans below apply only to their original binaries.

All 130 automated tests passed. The frozen executable completed all six simulated tasks and exported a report using an isolated application-data directory; genuine history remained untouched. The packaged mascot and dashboard modules were verified in the archive. The executable was opened in simulation mode for owner testing; final desktop capture did not establish fresh visual acceptance. No signing, real maintenance or public application release was performed. Existing manual Windows, accessibility, DPI, UAC and signing acceptance remains open.

The separately authorized website update was published to `main` as `b654a80530f6e8d4cacfb637e7b56c7ce6c39500`. GitHub Pages run `49184560906` succeeded, and live HTML, CSS, mascot and favicon matched the local website files. The published commit contains only those four website paths.

### Wordmark and Windows icon follow-up — 2026-12-14

The sidebar now pairs the mascot with a compact two-line wordmark. `GoblinWindow` supplies `Uxillary.MaintenanceGoblin` before native window creation, replacing ttkbootstrap's taskbar identity, and passes the bundled ICO at construction. The rebuilt unsigned v0.3.0 executable is 22,264,973 bytes, SHA256 `72022e5427cc655cd252aad0e0868d1d2ef1eecdbba941e977eb6e5478ef4a94`; this supersedes the earlier December 14 artifact above.

A broad regression run exposed two failing startup tests after the window class changed: outdated constructor mocks opened real empty windows and waited for them to close. All startup/trust constructor mocks now target `GoblinWindow`, with a regression asserting the taskbar identity. The 30 startup, trust and permission checks pass; the full GUI suite was not repeated after that correction. The newly frozen executable completed six simulated tasks and exported its report using isolated application data. Desktop inspection verified a single rebuilt dashboard window with the goblin title-bar icon and balanced sidebar. Remaining release acceptance is unchanged.

Fresh Overview and History screenshots show the rebuilt app in simulation mode, with an isolated simulated session rather than genuine maintenance history. Website-only commit `7d85e0b3cf5dbf0fbae949471ef70f9fc72c32a3` publishes those previews, matching website wordmarks, two linked Windows guides and sitemap updates. Every preview is explicitly labelled v0.3 testing; the public application download stays v0.2.0.

## Source polish follow-up — 2026-12-11

The source now uses a native save dialog for Logs and a shared atomic writer for log, diagnostic and history exports. View changes move keyboard focus out of hidden content; History and Toolbox links focus the destination list, and history refresh retains row focus. At 760×660, tighter spacing and hiding the empty activity console/inactive Stop control keep the first task selector visible in all three themes. Activity output stays visible after completion.

A local, isolated source preview on this Windows host verified the compact idle/completed layouts, a six-task simulation, the Full logs link and native save-dialog cancellation. Simulation history was temporary and discarded on close. These checks do not establish assistive-technology semantics, DPI scaling or packaged acceptance. The executable and hash recorded below predate this source follow-up; no replacement executable was built, scanned, signed or published. All existing release blockers remain open.

All **129 unit/regression tests passed**, including new export cancellation/Unicode/write-failure coverage and expanded real-Tk focus, compact layout and active/completed feedback checks. `git diff --check` passed. Existing legacy-theme deprecation warnings remain; they do not establish a current layout failure.

## Resolved blockers and evidence

- **Online audit:** network access outside the sandbox succeeded. The initial installed-environment audit found six unique advisory IDs in pip 24.3.1 (duplicate entries were returned), none in runtime dependencies. Pip is not bundled in the executable. Updated/pinned the build tool to pip 26.2; the final audit of **37 installed packages found no known vulnerabilities**, and pip check passed. CI now audits installed runtime AND build dependencies. This package audit does not certify the embedded Python/Tcl runtime.
- **Defender:** the original M05A executable and rebuilt candidate both returned scan exit 0, no threats found, using custom scans without remediation. No matching MaintenanceGoblin detection-history entry was returned. Defender service, antivirus and real-time protection were enabled; platform 4.18.26100.4, signatures 1.463.574.0, updated 2026-12-02 11:30:23 UTC. No exclusions, protection changes or explicit sample submissions. This is a local result, not a guarantee for other engines, later definitions or signed bytes.
- **Keyboard defects:** read-only output now supports Ctrl+A and Tab/Shift+Tab traversal; profiles precede task selection in focus order; Alt+1–6 moves focus out of the hidden page. Task selectors, filters, profile/theme controls, report surfaces and the sign-in switch have descriptive Windows fallback names. Native GetWindowText verified names without changing Tk text/entry contents; this does NOT verify screen-reader semantics.
- **Tests/build:** all **126 tests passed** (existing 122 plus four focused keyboard/naming tests); focused tests passed again after the final naming additions. All three themes, keyboard selection/traversal, fallback failure and unchanged entry contents are covered. Rebuilt one-file GUI v0.3.0; final frozen CLI six-task simulation, local log and simulation isolation passed. New accessibility module is bundled; pip is absent.
- **Read-only providers:** outside the sandbox, this host's snapshot returned 36 findings across all four groups (32 reported, two attention, two unknown; none unavailable). No identifying values were exported. This resolves local collection availability, not coverage of other hardware/policies or a health verdict.
- **M05A.1 artifact (2026-12-03; predates source polish):** dist/MaintenanceGoblin.exe, **21,567,861 bytes**, metadata v0.3.0, **NotSigned**. SHA-256/checksum file agreed at that check:

      6bf63a3a3886e6e5704b82e408f7ee39ea9fb0a8484750c2aabb404d02a9573b  MaintenanceGoblin.exe

- **Reused M05A evidence:** baseline executable hash eb0245bd5fbdcd9ec4460997a1df271870781e1c74db97309587507a5e057360; six packaged views and Alt+2–6 inspected at 96 DPI; asInvoker/PerMonitorV2/icon metadata verified; normal close exit 0. Simulation startup 2.356 seconds with warm cache, 542.7-second observation; 60.1-second idle window averaged 0.71% total host CPU, 77.4 MiB working set and about 41 MiB private memory. Those GUI/performance observations describe the baseline, not a fresh final-candidate GUI or long-term certification.

## Remaining accessibility blocker

Runtime is **Tk/Tcl 8.6.15**. Native inspection found both stock ttk and ttkbootstrap TButton widgets use the TkChild Windows class; classic Tk Button uses Button. This, the baseline unnamed-pane UIA result and upstream [TIP 733](https://core.tcl-lang.org/tips/doc/trunk/tip/733.md) point to Tk 8.6 accessibility-provider limitations, with application naming/focus defects on top. Upstream assigns native accessibility work to Tk 9.1 and describes Windows MSAA/UIA differences; an upgrade alone must not be treated as Narrator certification.

Best-effort HWND names use [SetWindowTextW](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setwindowtextw). They cannot supply tree rows, toggle/value/selection patterns or live announcements. Existing native Windows file/confirmation dialogs are retained. Swapping themed buttons for classic buttons cannot establish accessibility for the entire interface and would require visual/behavioral acceptance.

The UIA inspection service failed with “unknown or expired node_repl continuation” before and after one reset; further automation stopped. **No fresh UIA or Narrator/NVDA compatibility claim.** Owner verification remains mandatory; if semantics fail, approve a focused provider/runtime remedy before further implementation. No framework migration is authorized.

## Packaging and signing review

- **One-directory:** removes one-file temporary self-extraction and may change heuristic signals, but lower false-positive risk is an inference, not a measured result here. Both scanned one-file candidates were clean. No alternative distribution was built or selected. [PyInstaller's operating-mode guidance](https://pyinstaller.org/en/stable/operating-mode.html) also warns about elevating one-file programs and temporary-library tampering; owner security review of extraction permissions is still required before real elevated acceptance. Changing format needs approval.
- **Signing:** the current PFX-only importer cannot consume a non-exportable hardware/cloud key. Hardware-backed certificates require a provider-backed store/CSP/KSP signing path; cloud services require their authenticated adapter/action. See [SignTool](https://learn.microsoft.com/en-us/windows/win32/seccrypto/signtool) and [Microsoft signing integrations](https://learn.microsoft.com/en-us/azure/artifact-signing/how-to-signing-integrations). A rotating cloud certificate also conflicts with a permanently pinned leaf thumbprint. Owner must approve the provider, authenticated identity and certificate-pinning/rotation policy. No credentials or provider integration were changed. Existing checks still reject unsigned, wrong-signer, untrusted or untimestamped output, verify again after artifact transfer, and generate checksums only after signing.

## Exact manual owner actions

**On this Windows host; another OS is not inherently required:**

1. Run `.\dist\uac-fix\MaintenanceGoblin.exe --test` in PowerShell. With Narrator and preferably NVDA, visit all six views using Alt+1–6 and Ctrl+Tab. Use Tab/Shift+Tab, arrows, Space and Enter. Check names such as “Select SFC Scan”, “Search maintenance history” and “Maintenance profile”, plus announced roles, checked/selected values, results and errors. Copy a report with Ctrl+A/Ctrl+C and leave it with Tab. Export text/CSV, cancel then confirm deletion of test records only. Record missing announcements; keep accessibility blocked if roles/states are unusable.
2. Close simulation. As a split-token administrator, launch the current candidate normally, select Windows Repair, Run and accept the plan, then **cancel UAC**: selections must survive and no task/session may start. **Approving UAC now starts the confirmed real plan automatically after reopening; do not approve solely to inspect the dashboard.** Verify that continuation only when a real maintenance run is explicitly authorized: one Run click, one plan confirmation, UAC approval, then the exact selected tasks execute once. Never automate the secure desktop.
3. Create a simulation session unelevated; note its UUID and close. Run:

       Start-Process .\dist\uac-fix\MaintenanceGoblin.exe -Verb RunAs -ArgumentList '--test'

   Approve as the SAME account. Find that UUID, run another simulation, close, and verify it unelevated. Read any existing genuine history from both tokens; do not create a real maintenance session. Different-account UAC correctly uses a different store. Review the one-file extraction risk above before this elevated test.
4. At 100%, 150% and 200%, test all themes at minimum 760×660 client size and maximized: visible focus, reachable Run/export/confirmation controls, readable content. A mixed-DPI move requires a second appropriately configured display or VM display setup, not necessarily another OS.

**Requires an isolated/additional environment or owner signing authority:**

5. Use clean supported Windows 10 and Windows 11 x64 VMs without Python for final packaged checks; use a current patched Python 3.11 builder/CI for build, metadata and audit acceptance. Re-run the simulation workflows, native Toolbox launches without changes, provider availability/policy handling and normal/--startup idle launches. On disposable VMs only, verify sign-in startup at the next permitted sign-in; do not restart. Observe 15 minutes idle plus repeated refresh/simulation/open-close cycles. These OS/clean-machine/provider variations cannot be established on this single development host.
6. Supply an authorized exportable PFX on a disposable signer, OR approve a hardware/cloud integration and its pinning policy. Keep fail-closed verification. After authorized signing, run scripts\verify-release.ps1 with the approved SIGNING_THUMBPRINT, require Valid status, correct publisher and timestamp, regenerate the checksum and verify transferred bytes. Re-scan the signed file and record its new hash/Defender versions. No tag push or publication until separately approved. Only if an actual detection occurs, approve submission of that exact binary to [Microsoft Security Intelligence](https://www.microsoft.com/en-us/wdsi/filesubmission); do not add exclusions or disable protection.

## Release readiness verdict

**Owner-approved unsigned v0.3.0 publication; full technical acceptance remains incomplete.** Package vulnerability auditing, local Defender uncertainty and the confirmed keyboard defects are resolved within their measured scope. Accessibility semantics, trusted signing and owner-assisted Windows/UAC/DPI/clean-machine acceptance remain open. The owner explicitly accepted publication with those limitations; they are not reported as passed. Future rebuilding/signing requires renewed final-artifact hash and scan verification, and automated production signing remains mandatory.

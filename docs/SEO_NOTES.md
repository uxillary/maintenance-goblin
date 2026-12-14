# Website search review — 2026-12-14

The homepage leads with the actual product, a consistent mascot/wordmark, and a concise Windows-maintenance description. Release metadata and download links identify v0.3.0, with direct executable/checksum links and an unsigned-build notice. Screenshots retain explicit simulation labels; publishing does not imply verified screen-reader or complete Windows acceptance.

Two substantive pages address tool-selection questions: SFC versus DISM and Windows disk cleanup. They include app-specific behaviour, practical limits, links to Microsoft's underlying guidance, authorship, dates, distinct titles/descriptions, canonical URLs, Article/BreadcrumbList data and reciprocal links. Homepage guide cards and the XML sitemap expose both pages without JavaScript. No search-volume or ranking claims are inferred from this review.

Local checks cover the three pages' headings, canonical URLs, JSON-LD, linked files, images, fragment destinations and sitemap syntax. A desktop homepage render and a narrow guide render were inspected. The guide grid allows content to shrink at narrow widths. Fresh screenshots are 130 KB and 91 KB; explicit image dimensions limit layout shifts, with the hero image prioritised and gallery images lazy-loaded.

Website-only commit `7d85e0b3cf5dbf0fbae949471ef70f9fc72c32a3` deployed successfully in GitHub Pages run `49200287844`. All seven changed live resources (HTML, CSS, sitemap, two guides and two screenshots) returned HTTP 200 and matched local bytes, normalising text line endings.

For subsequent measurement, use Search Console URL inspection and submit the deployed sitemap, then review impressions, queries and click-through rates before choosing another article. No authenticated Search Console account or indexing report was available in this task, so indexing and organic-traffic changes are unverified. GitHub Pages serves this site under `/maintenance-goblin/`; the project's `robots.txt` is below the host root and cannot control host-wide crawling. Indexable page metadata, linked URLs and the submitted sitemap are the available project-level controls.

References: [Google's SEO Starter Guide](https://developers.google.com/search/docs/fundamentals/seo-starter-guide), [Microsoft SFC/DISM guidance](https://support.microsoft.com/en-us/windows/experience/backup-recovery/use-the-system-file-checker-tool-to-repair-missing-or-corrupted-system-files), [Windows storage guidance](https://support.microsoft.com/en-gb/windows/experience/storage-filemanagement/free-up-drive-space-in-windows).

## Search-led guide expansion — 14 December 2026

Status: both content batches are committed in `34363cf` (`Expand Windows maintenance guide library`) and were pushed to `main` on 14 December 2026. GitHub Pages deployment and live readback succeeded; see the consolidation record below. The earlier deployment evidence above belongs to the original three-page site.

### Audience and page choices

Focus on Windows users who have a concrete maintenance question and could benefit from selectable tasks, readable output and local reports. Each page answers the question with built-in Windows options before explaining the app's role. No search-volume estimates, keyword-difficulty scores or traffic forecasts were available. These are relevance-led opportunities, not proven low-competition keywords.

| Search intent / example query | Destination | Useful connection to the download |
| --- | --- | --- |
| Windows maintenance checklist; monthly PC maintenance; how often to run SFC | `guides/windows-maintenance-checklist.html` — new | A routine covering backups, security, updates and storage, with a reviewed Goblin task plan where appropriate. |
| Slow Windows 11 PC; why is my PC slow? | `guides/slow-windows-pc.html` — new | Read-only Quick Check and real resource readings; directs process investigation to Task Manager. |
| Free up C drive space; Windows disk cleanup | `guides/windows-disk-cleanup.html` — refreshed | Explains Disk Cleanup versus Clear Temp and how to choose the tasks. |
| SFC vs DISM; which first; SFC DISM GUI | `guides/windows-system-file-repair.html` — refreshed | Actual commands, DISM-first order and the released Windows Repair profile. |
| Is it safe to delete temporary files; temp files in use | `guides/delete-temporary-files-windows.html` — new | Explains current-user TEMP scope, skipped files and the category-review alternative. |
| CHKDSK read-only; check disk without repair | `guides/chkdsk-read-only.html` — new | Exact read-only operation and current system-drive limitation; explains repair flags separately. |
| Should I defrag an SSD; Windows TRIM; Optimize Drives | `guides/ssd-trim-windows-optimize-drives.html` — new | Explains the app's media-aware `/O` operation and existing Windows scheduling. |

Live search research on 14 December 2026 found Microsoft documentation and competing utility guides for these tasks, plus GUI tool results for SFC/DISM. This demonstrates relevant vocabulary and existing competing answers; it does not establish demand, rankability or current indexing of this site. Broad slow-PC searches are competitive; the read-only CHKDSK, temporary-file scope and GUI workflow pages provide a closer match to the product's specific capabilities. Keep SFC/DISM variants on one established URL rather than generating near-duplicate landing pages.

### What changed

- A static `guides/` hub with seven visible question-led cards, CollectionPage/ItemList data and breadcrumbs. Homepage navigation and cards expose every article without JavaScript. The new checklist also has links from each established article's footer.
- The README links to the public guide hub so repository visitors can find practical help after publication.
- Five substantive guides with immediate answers, visual decision cards, instructions, result interpretation, app-specific limitations, author identity, publication date and Microsoft references. Related articles connect the repair, storage and troubleshooting topics. The SFC guide now covers failed repairs, DISM completion and the latest CBS log entries without creating a competing page for the same search intent.
- Unique titles, descriptions, canonical URLs and sharing metadata; Article and BreadcrumbList data on articles; all nine canonical pages included in the sitemap. Verbose search titles were shortened while keeping descriptive visible headings. SoftwareApplication metadata now includes the visible free price. No fabricated ratings or promised rich-result eligibility.
- The two original guides now describe the released v0.3.0 profiles and download. Existing article URLs are preserved. Homepage executable/checksum links are pinned to v0.3.0 to match the visible version; update them with the next release.
- Guide download sections explain the practical benefit, Windows x64 requirement and unsigned-build notice before directing readers to the homepage download details. The app remains accurately described without registry cleaning, RAM boosts or guaranteed performance gains.
- The homepage download section includes expandable SHA-256 verification and first-launch guidance. It explains that opening the dashboard runs no maintenance, and directs readers to Quick Check or the checklist. Verification is not presented as a publisher signature.
- Existing styling is reused, with responsive answer cards and download panels. No new runtime dependency, tracking script or JavaScript requirement was added.

### Validation for this batch

Local HTML checks passed for nine pages: unique titles/descriptions, one H1, expected canonical, valid JSON-LD, breadcrumb destinations, image dimensions/alt attributes, 244 local links/assets/fragments, no stale v0.2.0 copy and exact sitemap coverage. `git -c core.safecrlf=false diff --check` passed. Inspected the rendered desktop hub and a 390-pixel-wide CHKDSK article, then the new checklist and expanded mobile download instructions. Mobile content had no elements extending past the viewport; the long verification command scrolls within its code block. Confirmed the guide-to-download destination shows the v0.3.0 executable, checksum and unsigned notice. These are local website checks, not new application acceptance or live indexing evidence.

### Publication and measurement

1. Completed: the reviewed content batches were published through the existing GitHub Pages process. Fourteen HTML, CSS and sitemap resources returned HTTP 200 and matched the reviewed content after normalising line endings. See the consolidation record below.
2. In a verified Google Search Console property, submit `https://uxillary.github.io/maintenance-goblin/sitemap.xml` and inspect the hub plus the five new article URLs. Check canonical/indexing reports. No authenticated Search Console data or submission was available here. The subpath `robots.txt` cannot set host-wide crawl policy; do not treat it as a newly effective control.
3. Record an initial 28-day Search Console view by page and query, then compare subsequent periods. Use impressions to learn which questions are being discovered, clicks/CTR to review titles, and indexing exclusions to diagnose discovery problems. A sitemap or indexing request does not guarantee inclusion or rank.
4. Record the executable's GitHub release asset download count at publication and after each measurement period. That is an aggregate, repeat-download-inclusive counter, not unique users, installations or attribution to a particular guide. Page-to-download attribution would require a separately configured website analytics solution; none was silently added.
5. Build relevant discovery links after publication: point the repository's website/docs links at the public hub and offer a useful, specific guide when answering an appropriate Windows community question. Seek independent reviews from people who can actually try the tool. External posting, directory submissions and outreach were not performed. Avoid paid link packages, mass submissions and duplicate articles.

Extend the cluster only when observed questions reveal a gap. Improve a page that gets impressions before adding another article for the same intent. Keep Windows instructions, release details, screenshots and links current; record substantive review dates rather than automatically refreshing every page's date.

The checklist adds routine-care intent alongside symptom-led searches. Search research also found established publisher and vendor checklists, so it is not treated as an easy-ranking opportunity. Its distinct value here is the concrete boundary between recurring reviews, built-in Windows scheduling and the app's selected maintenance tasks. Microsoft's backup, security and repair references support the underlying Windows options; the suggested monthly review is clearly identified as editorial advice.

Research references: [Google Search Essentials](https://developers.google.com/search/docs/essentials), [Google's helpful-content guidance](https://developers.google.com/search/docs/fundamentals/creating-helpful-content), [Google sitemap guidance](https://developers.google.com/search/docs/crawling-indexing/sitemaps/overview), [Microsoft PC performance](https://support.microsoft.com/en-us/windows/experience/performance-optimization/tips-to-improve-pc-performance-in-windows), [CHKDSK reference](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/chkdsk), [Windows drive optimisation](https://support.microsoft.com/en-us/windows/experience/storage-filemanagement/defragment-optimize-your-data-drives-in-windows), [defrag parameters](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/defrag).

## Second content batch — 14 December 2026

The owner requested more of the same useful, search-focused content. Added three distinct troubleshooting guides, taking the library to ten articles and twelve indexable pages including the homepage and hub. This batch is included in published commit `34363cf` alongside the earlier work. Publication does not establish indexing or traffic gains.

| Search intent | New page | Specific value and product fit |
| --- | --- | --- |
| 100% disk usage; disk busy but not full | `guides/100-percent-disk-usage-windows.html` | Separates active time, transfer rate and capacity; guides process inspection through Task Manager and Resource Monitor. Explicitly distinguishes Goblin's capacity ring from live disk activity. |
| Windows crash history; how to open Reliability Monitor | `guides/windows-crash-history-reliability-monitor.html` | Explains event timing, technical details, app failures versus Windows restarts, and the Toolbox launch. Goblin session History is clearly distinguished from Windows crash history. |
| Windows Memory Diagnostic; where are the memory test results? | `guides/windows-memory-diagnostic-results.html` | Covers saved work and restart choices, locating a dated result in Event Viewer, interpreting missing results and separating RAM usage from fault testing. Describes the Toolbox launch without claiming Goblin performs or imports the test. |

These topics came from live searches and the actual allowlisted entries in `src/windows_toolbox.py`, cross-checked against read-only diagnostics in `src/diagnostics.py`. They cover narrower user questions than the general slow-PC guide. Research found competing troubleshooting pages and repeated community questions, not measured search volume or keyword difficulty. No claim is made that these pages will rank easily.

The three pages reuse the existing visual answer cards, table styles, section navigation and accurate download disclosure. Each has a unique title/description, canonical, sharing metadata, Article/BreadcrumbList data, named authorship and current publication date. The hub's visible cards and ItemList, the sitemap and relevant established articles link to the new pages. A compact three-link homepage panel exposes them directly without expanding the full homepage card library.

Validation passed for twelve pages and 336 local references: titles/descriptions, canonical URLs, parsed JSON-LD, headings, image dimensions/alt attributes, linked assets, file/fragment destinations and exact sitemap coverage. Whitespace checks passed. Rendered the crash-history guide at desktop size and the memory guide at 390 pixels; the mobile page had no horizontal overflow. Confirmed all three new homepage links fit and point at the intended articles. Prior accepted layout checks were reused; no application operations or real diagnostic tests were run for this website work.

References: [Microsoft perfmon command](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/perfmon), [Microsoft unexpected-restart guidance](https://support.microsoft.com/en-us/windows/experience/performance-optimization/troubleshooting-windows-unexpected-restarts-and-stop-code-errors), [Microsoft memory-test workflow](https://support.microsoft.com/en-us/windows/experience/performance-optimization/how-to-fix-error-0xa-irql-not-less-or-equal), [Microsoft Q&A on Reliability Monitor access](https://learn.microsoft.com/en-us/answers/questions/1632789/could-someone-just-confirm-that-this-is-how-to-fin), [Microsoft Q&A on memory result lookup](https://learn.microsoft.com/en-us/answers/questions/3798299/how-to-check-results-of-memory-diagnostic). Community references are explicitly labelled in the articles; they are not represented as product documentation.

## Branch consolidation and publication — 14 December 2026

The owner requested a branch and GitHub cleanup. A fresh fetch showed that the working tree was already clean and all website content was saved in local commit `34363cf0a4e7de2e0a0d6430e0a432cc75e2bf57`, one commit ahead of `origin/main`. That commit changes only README and website/documentation files. The default branch was confirmed as `main`, and there were no open pull requests.

Fast-forwarded local `main` to the content commit and pushed it to `origin/main`. No application changes, release tags or executable assets were introduced by this publication. The existing release workflow triggers on version tags, not this branch push.

Deleted the following obsolete GitHub branches after verifying each tip was an ancestor of `main`. Exact-head leases protected the remote deletions against concurrent updates. Their commits remain reachable through `main`:

| Removed branch | Preserved tip |
| --- | --- |
| `codex/dashboard-redesign` | Remote: `8b31e71`; local content tip: `34363cf` |
| `codex/release-polish` | `5a4c022` |
| `codex/add-useful-free-tools-section-to-website` | `6fb3a95` |
| `codex/fix-attributeerror-in-tkinter.ttk` | `3b593ed` |

Removed the two corresponding local feature branches with Git's merged-branch check. The checkout is now on `main`, tracking `origin/main`; no other worktrees were present.

Publication evidence: [GitHub Pages run 49371037506](https://github.com/uxillary/maintenance-goblin/actions/runs/49371037506) completed successfully for content commit `34363cf`. All twelve public HTML pages, `styles.css` and `sitemap.xml` returned HTTP 200 and matched the reviewed local files after LF normalisation. Local heading/metadata/schema/link/sitemap validation also passed for twelve pages and 336 references. Live verification evidence is stored locally at `build/seo-live-verification-20261214.json`. Search Console setup and the first indexing inspection are recorded below; organic performance remains unmeasured.

## Google Search Console setup and indexing baseline — 14 December 2026

Created the exact URL-prefix property `https://uxillary.github.io/maintenance-goblin/` in the owner's existing Search Console account. Google confirmed **Ownership verified** using the homepage HTML tag. The tag was published in commit `0cdd89a927a1a2bad4510be4a6d4cc9637913a05`; [Pages run 49373808247](https://github.com/uxillary/maintenance-goblin/actions/runs/49373808247) succeeded and the live homepage returned the expected tag. Keep that tag in place to retain verification.

Submitted `https://uxillary.github.io/maintenance-goblin/sitemap.xml`. Google displayed **Sitemap submitted successfully**. The sitemap report subsequently showed **Couldn't fetch**, type Unknown and zero discovered pages; this is not recorded as successful sitemap processing. The exact submitted URL includes the project subpath.

Investigated that status without changing the already-valid sitemap. It returned HTTP 200 with `application/xml`, no `X-Robots-Tag`, and twelve valid URL entries. Host-root `robots.txt` returned 404, with no host-wide disallow rule observed. More decisively, Google's live URL inspection of the sitemap at **19:40:41 GMT on 14 December 2026** reported **URL is available to Google**, **Crawl allowed: Yes**, **Page fetch: Successful**, and **Indexing allowed: Yes**, using Google Inspection Tool smartphone. This confirms live fetch access; it does not mean the separate sitemap processor has finished or that any article is indexed. The sitemap XML itself was not submitted for indexing.

Inspected all twelve site pages through authenticated URL Inspection. Every page reported **Page is not indexed: URL is unknown to Google** at the time of inspection. The newly created property's aggregate reports also displayed **Processing data, please check again in a day or so**. Those messages are the initial baseline, not proof of a technical rejection or a promise that Google will index the pages.

| Inspected page (relative to the property) | Individual indexing request outcome |
| --- | --- |
| `guides/` | Accepted: Indexing requested |
| `guides/windows-maintenance-checklist.html` | Accepted: Indexing requested |
| `guides/slow-windows-pc.html` | Accepted: Indexing requested |
| `guides/delete-temporary-files-windows.html` | Accepted: Indexing requested |
| `guides/chkdsk-read-only.html` | Accepted: Indexing requested |
| `guides/ssd-trim-windows-optimize-drives.html` | Accepted: Indexing requested |
| `guides/100-percent-disk-usage-windows.html` | Accepted: Indexing requested |
| `guides/windows-crash-history-reliability-monitor.html` | Accepted: Indexing requested |
| `guides/windows-memory-diagnostic-results.html` | Accepted: Indexing requested |
| Homepage `/` | Google returned: We had a problem submitting your indexing request. Please try again later. No accepted-request claim. |
| `guides/windows-system-file-repair.html` | Inspected; included in sitemap; no separate request made |
| `guides/windows-disk-cleanup.html` | Inspected; included in sitemap; no separate request made |

Google confirmed that each of the nine accepted URLs was added to a priority crawl queue and that repeated requests do not change queue priority. Requests are not indexing confirmations. All eight newly added articles plus their guide hub have accepted requests. No CAPTCHA challenge was completed, and the homepage error was not repeatedly retried.

Next review: check the sitemap's processed status/discovered URLs and the nine requested URLs after Google has had time to crawl; review the homepage error again if needed. Keep the same sitemap URL. Use any subsequently reported exclusion reason and selected canonical to guide changes rather than deleting and resubmitting the sitemap or issuing duplicate requests. No scheduled automation was created.

[Open this property's sitemap report](https://search.google.com/search-console/sitemaps?resource_id=https%3A%2F%2Fuxillary.github.io%2Fmaintenance-goblin%2F). See [Google's Sitemaps report documentation](https://support.google.com/webmasters/answer/7451001) and [Google Search Central community guidance on the initial Couldn't fetch message](https://support.google.com/webmasters/thread/466845061/sitemap-shows-%E2%80%9Ccouldn%E2%80%99t-fetch%E2%80%9D-despite-successful-200-ok-live-test?hl=en-gb); neither replaces the actual processing and inspection results recorded above.

### Homepage retry and sitemap investigation — 14 December 2026

On the owner's requested follow-up, retried the previously failed homepage indexing request once. Google completed its eligibility check and displayed **Indexing requested**, confirming that the homepage was added to a priority crawl queue. The earlier submission error is resolved as a request outcome; this does not establish that the homepage is indexed. Its preceding index inspection still reported **URL is unknown to Google**.

Checked the sitemap's report and detail view again. It still showed **Couldn't fetch**, type Unknown, zero discovered pages and the generic **Sitemap could not be read** message, with no expandable or more specific failure detail. Both **Manual actions** and **Security issues** reported **No issues detected**.

Made one fresh submission of the same `sitemap.xml` URL without deleting the existing record, changing the sitemap's path or submitting variants. Google confirmed **Sitemap submitted successfully** again, but the subsequent report still showed **Couldn't fetch**. No sitemap-processing success is claimed.

Current public response checks confirmed the homepage and sitemap both return HTTP 200 without redirects or an `X-Robots-Tag`. The homepage's robots directive permits indexing and its canonical matches the submitted trailing-slash URL. The sitemap returns `application/xml`, has the correct sitemap namespace and contains twelve unique URLs, all within the verified property. The earlier successful Google live fetch at 19:40:41 remains the Google-side access evidence; it was not repeatedly rerun.

No site-side blocker or parsing defect was identified, so no homepage or sitemap code changes were made for this retry. Google has not exposed the exact cause of the remaining fetch/reporting state. Its official documentation lists general transient errors and low crawl demand among possible fetch-error causes; neither is established as this site's specific cause. Leave the valid sitemap submitted and check its next processing result rather than repeatedly resubmitting or changing working URLs.

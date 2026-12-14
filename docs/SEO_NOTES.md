# Website search review — 2026-12-14

The homepage leads with the actual product, a consistent mascot/wordmark, and a concise Windows-maintenance description. Release metadata and download links identify v0.3.0, with direct executable/checksum links and an unsigned-build notice. Screenshots retain explicit simulation labels; publishing does not imply verified screen-reader or complete Windows acceptance.

Two substantive pages address tool-selection questions: SFC versus DISM and Windows disk cleanup. They include app-specific behaviour, practical limits, links to Microsoft's underlying guidance, authorship, dates, distinct titles/descriptions, canonical URLs, Article/BreadcrumbList data and reciprocal links. Homepage guide cards and the XML sitemap expose both pages without JavaScript. No search-volume or ranking claims are inferred from this review.

Local checks cover the three pages' headings, canonical URLs, JSON-LD, linked files, images, fragment destinations and sitemap syntax. A desktop homepage render and a narrow guide render were inspected. The guide grid allows content to shrink at narrow widths. Fresh screenshots are 130 KB and 91 KB; explicit image dimensions limit layout shifts, with the hero image prioritised and gallery images lazy-loaded.

Website-only commit `7d85e0b3cf5dbf0fbae949471ef70f9fc72c32a3` deployed successfully in GitHub Pages run `49200287844`. All seven changed live resources (HTML, CSS, sitemap, two guides and two screenshots) returned HTTP 200 and matched local bytes, normalising text line endings.

For subsequent measurement, use Search Console URL inspection and submit the deployed sitemap, then review impressions, queries and click-through rates before choosing another article. No authenticated Search Console account or indexing report was available in this task, so indexing and organic-traffic changes are unverified. GitHub Pages serves this site under `/maintenance-goblin/`; the project's `robots.txt` is below the host root and cannot control host-wide crawling. Indexable page metadata, linked URLs and the submitted sitemap are the available project-level controls.

References: [Google's SEO Starter Guide](https://developers.google.com/search/docs/fundamentals/seo-starter-guide), [Microsoft SFC/DISM guidance](https://support.microsoft.com/en-us/windows/experience/backup-recovery/use-the-system-file-checker-tool-to-repair-missing-or-corrupted-system-files), [Windows storage guidance](https://support.microsoft.com/en-gb/windows/experience/storage-filemanagement/free-up-drive-space-in-windows).

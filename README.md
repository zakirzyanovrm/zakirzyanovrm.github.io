# Ruslan Zakirzyanov research website

An English-language academic website for GitHub Pages. Every released publication has a static HTML page, scholarly citation metadata, an English overview, its complete available abstract, and BibTeX/RIS exports. Search and filters progressively enhance the complete HTML catalogue.

## Local preview

Requires Python 3.10 or later. No third-party packages are needed to build or serve the website.

```powershell
python preview.py
```

On Windows, `start-preview.cmd` runs the same command. The browser opens at `http://127.0.0.1:8000/`. Stop the server with Ctrl+C. A preview build uses `noindex,nofollow` and disallows crawlers.

## Build and validate

```powershell
python build.py --production
python validate.py
```

The output is `dist/`. Validation checks internal links, language, canonical URLs, publication metadata, author order, same-directory PDF URLs, citation downloads, sitemap coverage and accidental inclusion of private files.

## GitHub Pages

The website is hosted at https://zakirzyanovrm.github.io. Its public source repository is https://github.com/zakirzyanovrm/zakirzyanovrm.github.io.

Deployment configuration:

1. Use the repository `zakirzyanovrm/zakirzyanovrm.github.io`.
2. Push the project source on `main`, excluding everything ignored by `.gitignore`.
3. In repository Settings > Pages, keep GitHub Actions as the publishing source. Do not select deployment from a branch: it can publish the repository README instead of the generated website.
4. The included workflow builds, validates and deploys only `dist/`.
5. After deployment, check the public HTML, PDF URLs, robots.txt and sitemap.xml. Later check individual paper titles in Google Scholar; indexing and citation counts are not guaranteed.

For a different domain or repository path, edit `site_url` in `data/site.json` before the production build. Stable publication IDs determine permanent URLs; keep them unchanged when updating a record.

## Editing content

- `data/site.json`: author, profiles, contact information and canonical domain.
- `data/publications.json`: author-authorized public records. Use `published`, `accepted`, or `manuscript` to distinguish publication status. Keep works excluded by the author in the ignored `review/` folder.
- `data/researchers.json`: curated researchers, topic descriptions and verified profile or reading links, published under Research > Selected researchers.
- `media/papers/`: prepared copies of documents cleared for this personal site; originals remain outside the project.
- `build.py`: static page templates and bibliography export.
- `assets/styles.css` and `assets/site.js`: presentation and optional browser interactions.

A record must contain an English title, ordered author names, year, publication type, venue, status, complete available abstract, overview, contributions, limitations, research topics and its verified original URL or DOI where available. Use publication dates for published work and the manuscript year for unpublished work; never substitute the website upload date. Use `abstract_kind` to distinguish original English text, a complete translated abstract, or an overview when the source has no abstract.

Each hosted PDF has its own file/version/language/license record in `files`. The first file becomes `paper.pdf` beside the HTML abstract; additional versions retain separate filenames. A Russian and an English proceedings item may have separate pagination and DOI records: keep the distinction explicit.

`review/` contains the local audit trail and withheld records. It is not part of the site or source release. Do not copy the parent `01_My papers` or `tmp` directories into a public repository.

## Version and rights policy

An AAM is a final author-accepted text, not an arbitrary PDF carrying an added label. Author translations, accepted manuscripts and publisher versions are identified separately. Retain required publisher notices, source citations and per-file licenses. Do not apply a blanket website license to the papers.

Only files authorized for release in the local preparation record are copied into `dist/`. Works explicitly withheld by the author remain outside the public source and deployment. Permission to host a file is recorded separately from its publication status and reuse license. Works without established final bibliographic details are labeled author manuscripts, use unpublished citation types, and do not claim a published proceedings record. Records without an available copy can link to their original publication or an existing public author manuscript.

The website uses no third-party fonts. Optional Google Analytics 4 is disabled until a measurement ID is configured, and loads only in production on the configured site origin after the visitor allows analytics. Scholarly profiles and publication links open their own external services.

## Visitor analytics (Google Analytics 4)

GitHub's [Insights > Traffic](https://github.com/zakirzyanovrm/zakirzyanovrm.github.io/graphs/traffic) measures the **repository**, not visits to the published GitHub Pages website. Site analytics start collecting after GA4 has been configured and deployed; earlier visits cannot be recovered through this integration.

1. Open [Google Analytics](https://analytics.google.com/) with the Google account that should own the reports. Create an Analytics account if necessary, then a GA4 property for this research website. Choose the reporting time zone you want to use (for example, Moscow).
2. In Admin > Data streams, create a **Web** stream for `https://zakirzyanovrm.github.io`. Copy its **Measurement ID**, which starts with `G-`. The numeric property ID and stream ID are different identifiers.
3. In `data/site.json`, set `analytics.google_measurement_id` to that ID. An empty string disables analytics. The measurement ID is public configuration, not a password; never add Google credentials or API secrets to the repository.
4. In the web stream's Enhanced measurement settings, enable page loads, outbound clicks and file downloads. Under Page views > Advanced settings, disable **Page changes based on browser history events**: catalogue filtering updates the URL with `replaceState` and should not count as additional page views. Site search and form interactions can remain disabled.
5. Run `python -m unittest discover -s tests`, `python build.py --production` and `python validate.py`, then deploy through the existing GitHub Pages workflow.
6. Visit the published site, choose **Allow analytics**, open another page, and click a PDF link. Check **Realtime** in Google Analytics. Regular reports can take longer to populate. A blocked Google tag or declined consent will prevent collection.

Reports are private to the Google accounts granted access to the property; no report credentials are embedded in the site. Open [Google Analytics](https://analytics.google.com/) and select the property's reports:

| Report | What to inspect |
| --- | --- |
| Realtime | Recent activity and installation checks |
| Traffic acquisition | Sessions and referral sources |
| Pages and screens | Views of the home page and individual publications |
| Events > `file_download` | Clicks on PDF links when enhanced file-download measurement is enabled |

PDF events count **link clicks**, not completed downloads. Opening a PDF directly, without visiting an HTML page, does not execute the website's analytics script. No separate custom download event is sent, avoiding duplicate counting alongside GA4 enhanced measurement.

The visitor can decline analytics or change their choice with **Analytics preferences** in the footer. Before consent, the website makes no requests to Google Analytics and stores no analytics cookies. The choice itself is saved in browser local storage. Withdrawing consent stops further measurement, clears the host-only GA cookies, and updates other open tabs; it does not erase previously collected data in Google. Advertising consent and Google signals are disabled. The public privacy text in Versions & reuse changes with the production analytics configuration.

Local previews omit the analytics integration. Even when a production build is served on localhost or another origin, the script does not initialize Google Analytics. Refer to Google's documentation for [finding the measurement ID](https://support.google.com/analytics/answer/12270356) and [enhanced measurement](https://support.google.com/analytics/answer/9216061).

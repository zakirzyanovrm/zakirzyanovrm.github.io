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

The website uses no third-party fonts, analytics, tracking scripts or cookies. Scholarly profiles and publication links open their own external services.

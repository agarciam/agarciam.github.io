# Andrés García-Medina — projects and resources

Static GitHub Pages portfolio at https://agarciam.github.io/. Original HTML notebooks and images are preserved. The site uses plain HTML, CSS and JavaScript; browsing it makes no GitHub API requests and requires no framework or tracking service.

## Generate

Use Python 3.9 or later with the standard library only:

```sh
python3 build_index.py
```

The generator retrieves **all public owner repositories**, paginating at 100 results, and cross-checks the public count. It then excludes all repositories marked `fork: true` before inspection, website discovery and card generation. Only original public repositories owned by `agarciam` appear in the portfolio. It inspects topics, README files and root documentation; checks `has_pages`, homepage URLs, accessible Pages metadata and the conventional Pages URL for every repository. Requests follow redirects and require an HTML response for website verification. No credentials or private endpoints are used.

`discovery_report.json` includes inventory, inspected content, website status, HTTP errors, card metadata, document excerpts and counts. Pages metadata can require authentication; an inaccessible API response is recorded and direct HTTP checks still run. A failed conventional URL probe does not mean a repository claims to host a website. Candidate failures are counted separately from verified project websites. The report separates the total public discovery count, eligible original repositories, and excluded fork count; fork projects and their website checks are omitted.

If GitHub rate-limits discovery, explicitly run `python3 build_index.py --from-report` to reuse the last successful inventory and inspections while rechecking website URLs. The report records the inventory source and original discovery timestamp; this mode does not claim fresh repository discovery. The default never silently falls back to saved data.

On repository discovery failure, a nonzero exit and ignored `build_failure.json` explain the error; the previous index remains intact. Other inspection failures are recorded individually and never remove a repository. HTML output replaces the index atomically only after discovery, coverage checking and rendering succeed. GitHub's unauthenticated rate limits can require retrying later. The generator uses raw public README URLs to conserve API requests.

## Maintain the catalog

New original public repositories under `agarciam` appear on the next successful build. Archived original repositories remain visible with status labels. Forks are excluded automatically, including when a manual override exists. The top-level `exclude_repositories` list in `portfolio_overrides.json` excludes additional repositories by exact name before inspection and card generation; it currently excludes `gettingStartedTensorflow`, the GitHub profile repository `agarciam/agarciam` (configured as `agarciam`), and the portfolio source repository `agarciam.github.io`. Empty categories are hidden from the page and navigation. Discovery counts retain excluded names for audit purposes, while `eligible_repositories` and `repositories_represented` count only included projects. No manual list of repositories limits discovery.

Add standalone `.html` files anywhere in this repository, keeping dependencies at their original relative paths. Generation discovers these recursively, excluding hidden directories, `assets`, `vendor`, `node_modules`, `__pycache__` and `index.html`. Put technical HTML assets or generated navigation pages in `exclude_html`. Individual lessons that are already part of a dedicated course should also go in this exclusion list, with the course represented by its repository card. Existing original filenames, including spaces and accents, are URL-encoded rather than renamed.

Edit `portfolio_overrides.json` for curated descriptions. Repository keys are exact GitHub names; document keys are exact relative paths. Supported fields: `title`, `description`, `category`, `resource_type`, `website`, `featured`, `publication_url`, `related_pages`, plus `documentation_url`, `download_url`, `dataset_url`. Manual metadata takes precedence over inference; website links are displayed only after HTTP verification. Use one of the seven category names already in the file. A `related_pages` array of local document paths merges these into the repository card; standalone documents otherwise get their own cards. Website and repository links are rendered in one card. Featured cards appear first inside their category.

Use **Source Data & Datasets** with `resource_type: "Source dataset"` for repositories containing only source data and supporting documentation. Set `dataset_url` to the verified data file or data directory; its card displays **View source data** as the primary link. Repositories that also contain analysis code remain in their scientific category. Classification is curated from inspected contents rather than inferred from a repository name alone. The high-dimensional covariance repository is currently the data-only entry; its featured placement is retained without duplicating its card.

Python Analytics for Business Intelligence is classified under **Teaching & Educational Resources**. The portfolio source card and footer source link are hidden.

Register an independent project website using the repository's `website` override; setting the public repository homepage also enables discovery. The faculty training course is explicitly registered. No changes to other project sites are necessary.

This site is a topic-based resource catalog. The header links to the academic website for background, roles, research interests and professional contact links, and to GitHub for repository activity and contributions. It does not repeat the academic biography or full profile-link list. Person structured data retains the curated identity metadata in `identity`; only Academic website and GitHub from `identity.links` appear in the header. Roles, interests and additional links were consolidated from https://sites.google.com/view/andresgm/home; verification sources appear under `identity.evidence`. Email and the business website are excluded from Person `sameAs`. Add publication identifiers only after checking source documentation or publisher metadata.

## Test locally

```sh
python3 validate_portfolio.py
python3 -m http.server 8000
```

Open http://localhost:8000/. Validation checks repository coverage, deduplication, document paths and URL encoding, internal links, sitemap XML, original HTML/image preservation against Git HEAD and API failure handling. If Chrome or Chromium is installed, it also executes search and tests desktop/mobile grids and mobile overflow. No browser dependencies are installed. It reports parsing checks separately from formal HTML conformance. Review `validation_report.json`, external failures in `discovery_report.json`, and all local resources in a browser. The publication pages and original notebook scripts may depend on external services.

## Publish

Review the generated files and reports, then run from this repository:

```sh
git add .gitignore README.md build_index.py validate_portfolio.py portfolio_overrides.json portfolio.css portfolio.js index.html sitemap.xml robots.txt discovery_report.json validation_report.json html_validation.json
git commit -m "Build comprehensive academic portfolio from public repositories"
git push origin HEAD
```

In GitHub **Settings → Pages**, select **Deploy from a branch**, the branch you pushed, and **/(root)**. If already configured, pushing that branch triggers deployment. Generation runs locally before publication; GitHub Pages serves only static output. Do not add `.venv`, editor metadata or failure-test output.

The initial generated index was also submitted to the W3C Nu HTML validator: `html_validation.json` records its response (zero errors and warnings). Repeat after changing templates:

```sh
curl -Ls 'https://validator.w3.org/nu/?out=json' -H 'Content-Type: text/html; charset=utf-8' --data-binary @index.html -o html_validation.json
```

Layout uses two columns on desktop and one on mobile. The last card in an odd-sized category fills the row; search recalculates this layout for the visible results.

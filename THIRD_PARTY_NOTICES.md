# Third-party notices

Ermes Knowledge is distributed under the PolyForm Noncommercial License 1.0.0 (see `LICENSE`). It bundles
no third-party source code, but depends on the open-source packages listed here.
Each remains under its own license, held by its respective authors.

Generated from installed package metadata and `frontend/package-lock.json` by
`scripts/generate_third_party_notices.py`. Do not edit by hand: regenerate it.
`tests/test_third_party_notices.py` fails when it no longer matches
`requirements.txt`, which is how four missing entries were found.

## Licence summary

Most dependencies are permissive (MIT, BSD, Apache-2.0, ISC). The exceptions
are listed here rather than averaged away, because an organisation with a
policy on copyleft needs to see them before adopting the product.

| Package | License | Where it applies |
|---|---|---|
| `psycopg` (Python) | LGPL-3.0-only | see the note below |
| `caniuse-lite` (JavaScript) | CC-BY-4.0 | build time only, not shipped in the bundle |
| `@axe-core/playwright`, `axe-core`, `lightningcss` (+11 more) (JavaScript) | MPL-2.0 | build time only, not shipped in the bundle |
| `@fontsource-variable/jetbrains-mono`, `@fontsource-variable/source-serif-4` (JavaScript) | OFL-1.1 | build time only, not shipped in the bundle |

**`psycopg` (LGPL-3.0) is optional.** It is the PostgreSQL driver: the product
runs entirely on SQLite without it, and `ERMES_DATABASE_URL` is what turns the
PostgreSQL backend on. Used unmodified as an imported library, the LGPL does
not extend its terms to Ermes; it does require that whoever receives the
software can replace that library, which a `pip install` already allows.
An organisation that forbids (L)GPL outright can drop the line from
`requirements.txt` and stay on SQLite — nothing else depends on it.

**MPL-2.0 and CC-BY-4.0 on the JavaScript side** come from build tooling
(`lightningcss`, pulled in by Tailwind, and the `caniuse-lite` data set).
They are not modified and not redistributed in the built frontend.

## Python — runtime and test dependencies

Declared in `requirements.txt`.

| Package | Version | License |
|---|---|---|
| `argon2-cffi` | 25.1.0 | MIT |
| `boto3` | 1.45.8 | Apache-2.0 |
| `defusedxml` | 0.7.1 | PSFL |
| `fastapi` | 0.165.2 | MIT |
| `filelock` | 4.3.3 | MIT |
| `httpx` | 0.29.0 | BSD-3-Clause |
| `langfuse` | 4.18.0 | MIT |
| `numpy` | 2.4.6 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 |
| `prometheus-client` | 0.26.0 | Apache-2.0 AND BSD-2-Clause |
| `psycopg` | 3.3.9 | LGPL-3.0-only |
| `pydantic` | 2.14.4 | MIT |
| `PyJWT` | 2.15.1 | MIT |
| `pypdf` | 7.2.0 | BSD-3-Clause |
| `pypdfium2` | 5.15.2 | BSD-3-Clause, Apache-2.0, dependency licenses |
| `pytesseract` | 0.3.13 | Apache License 2.0 |
| `pytest` | 9.2.0 | MIT |
| `pytest-asyncio` | 1.5.0 | Apache-2.0 |
| `pytest-benchmark` | 5.3.1 | BSD-2-Clause |
| `pytest-timeout` | 2.4.0 | MIT |
| `python-docx` | 1.2.0 | MIT |
| `python-dotenv` | 1.2.4 | BSD-3-Clause |
| `python-multipart` | 0.0.34 | Apache-2.0 |
| `pywin32` | 311 | PSF |
| `striprtf` | 0.0.35 | BSD-3-Clause |
| `uvicorn` | 0.55.0 | BSD-3-Clause |

## JavaScript — application and build dependencies

Declared in `frontend/package.json` (28 direct, 396 resolved in the lock file).

| Package | Version | License |
|---|---|---|
| `@axe-core/playwright` | 4.14.1 | MPL-2.0 |
| `@eslint/js` | 10.0.1 | MIT |
| `@fontsource-variable/jetbrains-mono` | 5.3.1 | OFL-1.1 |
| `@fontsource-variable/source-serif-4` | 5.3.2 | OFL-1.1 |
| `@playwright/test` | 1.65.2 | Apache-2.0 |
| `@tailwindcss/postcss` | 4.3.5 | MIT |
| `@testing-library/jest-dom` | 6.9.1 | MIT |
| `@testing-library/react` | 16.3.3 | MIT |
| `@testing-library/user-event` | 14.6.14 | MIT |
| `@types/react` | 18.3.31 | MIT |
| `@types/react-dom` | 18.3.7 | MIT |
| `@vitejs/plugin-react` | 4.7.0 | MIT |
| `eslint` | 10.16.0 | MIT |
| `eslint-plugin-react-hooks` | 7.1.1 | MIT |
| `eslint-plugin-react-refresh` | 0.5.8 | MIT |
| `globals` | 17.15.0 | MIT |
| `jsdom` | 29.1.1 | MIT |
| `lucide-react` | 0.577.0 | ISC |
| `openapi-typescript` | 7.13.0 | MIT |
| `pdfjs-dist` | 6.5.438 | Apache-2.0 |
| `postcss` | 8.5.34 | MIT |
| `react` | 18.3.1 | MIT |
| `react-dom` | 18.3.1 | MIT |
| `tailwindcss` | 4.3.5 | MIT |
| `typescript` | 5.9.3 | Apache-2.0 |
| `typescript-eslint` | 8.74.0 | MIT |
| `vite` | 7.3.8 | MIT |
| `vitest` | 4.1.12 | MIT |

Licenses across the full resolved tree: MIT (318), Apache-2.0 (23), ISC (15), MPL-2.0 (14), BSD-2-Clause (8), BlueOak-1.0.0 (6), BSD-3-Clause (3), MIT-0 (2), OFL-1.1 (2), 0BSD (1), Python-2.0 (1), CC-BY-4.0 (1), CC0-1.0 (1), (MIT OR CC0-1.0) (1).

## Included in the Windows installer

`Ermes-Setup.exe` redistributes the Python packages above, except `psycopg` and
the test tools, together with:

- **Python 3.11** (PSF-2.0), the official embeddable build; licence in
  `python\LICENSE.txt`.
- **Tesseract OCR** and its `ita` and `eng` data (Apache-2.0), linked with
  Leptonica (BSD-2-Clause), libjpeg-turbo, libpng, libtiff, libwebp, OpenJPEG,
  giflib and zlib, all permissive; licences in `tesseract\licenze`.
- Microsoft Visual C++ runtime files, redistributed under Microsoft's terms.

`certifi`, `tqdm` and `orjson` are MPL-2.0 in whole or in part and are included
unmodified. The build stops if a GPL or LGPL component appears.

## Machine-readable SBOM

`sbom.json` is a CycloneDX 1.6 software bill of materials for the Python
dependency surface. Regenerate it whenever `requirements.txt` changes:

```powershell
.\.venv-ermes\Scripts\python.exe -m pip install cyclonedx-bom
.\.venv-ermes\Scripts\python.exe -m cyclonedx_py requirements requirements.txt -o sbom.json --output-format JSON
```

The generator warns about any dependency without an exact version, which is how
two unpinned requirements (`httpx`, `langfuse`) were found: `langfuse>=2.60.0`
was resolving to 4.14.4, two major versions past the declared floor, so CI and a
developer machine could install different code with nothing reporting it. Both
are now pinned.

## External services

These are not dependencies and are not redistributed. They run under their own
terms, and Ermes contacts them only when an administrator explicitly enables the
corresponding mode:

- **Ollama** — local model server, contacted only for embeddings, evidence
  verification, question rewriting or `local_ollama` answers.
- **OpenRouter and approved cloud providers** — contacted only when both the
  global consent flag and the per-library policy authorise it.
- **Slack, Microsoft Teams, Telegram** — contacted only for libraries with a
  registered chat integration.

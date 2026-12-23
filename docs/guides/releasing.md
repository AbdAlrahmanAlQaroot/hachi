# Releasing Hachi to PyPI

The project is published as `hachi-og` on PyPI.
The [Release workflow](../../.github/workflows/release.yml) publishes a version through PyPI Trusted Publishing when a `v*` tag is pushed or a GitHub Release is published, so no API token is stored in the repository.

## Current setup

The PyPI project and Trusted Publisher are active for `OpenGigantic/hachi`, with workflow `release.yml` and environment `pypi`.
The repository must keep a GitHub environment named `pypi` for the publish job.
If that environment is recreated, keep the same name and leave its protection rules blank unless a maintainer adds reviewers.
If the PyPI Trusted Publisher is ever recreated, confirm it names repository `OpenGigantic/hachi`, workflow `release.yml`, and environment `pypi`.

## Publish a release

1. Update `CHANGELOG.md` and bump `version` in `pyproject.toml`.
2. Run the full gate:
   ```bash
   uv run python scripts/preflight.py
   ```
3. Commit the release preparation, create a tag that matches the package version, and push the tag:
   ```bash
   git tag v0.4.0
   git push origin v0.4.0
   ```
4. Monitor the **Release** workflow under [Actions](https://github.com/OpenGigantic/hachi/actions).
   The `build` job verifies the tag against `pyproject.toml`, builds the web UI, builds the wheel and sdist, runs `scripts/verify_dist.py`, and smoke-tests the installed wheel.
   The `publish` job then uploads the artifacts to PyPI from the `pypi` environment.
5. Verify the release at [pypi.org/project/hachi-og](https://pypi.org/project/hachi-og) and with a clean install:
   ```bash
   uv tool install hachi-og
   hachi --version
   ```

A published PyPI version cannot be replaced.
If an artifact is wrong, fix the cause and release a new patch version.

## Troubleshooting

- Trusted Publisher not recognized: open the PyPI project Settings → Publishing page and confirm the entry is active for `OpenGigantic/hachi`, workflow `release.yml`, and environment `pypi`.
- Workflow fails with an auth error: confirm the GitHub `pypi` environment exists and matches the PyPI Trusted Publisher.
- Version mismatch: the workflow checks that the tag without `v` equals `pyproject.toml`'s version.
  The tag must be `v<version>`.

# Build and test

```sh
python -m unittest discover -s tests -v
python build.py
```

The build writes `dist/reqtable.pyz`.

## Formatting

Python is formatted with [ruff](https://docs.astral.sh/ruff/), configured in `ruff.toml`. Format before you commit:

```sh
ruff format .
```

CI runs `ruff format --check .` and fails the pull request if any file would change. It pins ruff `0.17.5`, so install the same version locally to get identical output (`pip install ruff==0.17.5`). Only formatting is enforced; lint rules are off.

## User acceptance testing

To check a change by hand before a release, run this from the repo root. It needs no install.

```sh
python uat.py
```

The script builds the working tree into a `reqtable.pyz`, builds every report that [the checklist](uat/UAT-CHECKLIST.md) needs, and serves a walkthrough page at `http://localhost:47822/`. It puts all of this in `.uat-runs/<version>-<time>/`, which git ignores. The page shows one step at a time with buttons that open the report for that section. Mark each step Pass, Fail or Skip, and add a note. Your answers are kept in the browser, so you can close the page and come back. **Download results** saves `uat-<version>-results.md`.

The script keeps serving until you press Ctrl+C. `python uat.py --resume` serves the latest run again, with your answers, and `--resume RUN` serves an earlier one. Commands in the checklist, such as `python reqtable.pyz ...`, work as written when you run them from the run folder in another terminal.

On a machine with no screen, such as a Raspberry Pi you reach remotely, the page opens in your own computer's browser. In a Rex terminal the script uses `rex open`, which needs Remote Control turned on in the Rex app's settings. Over SSH, connect with `ssh -L 47822:localhost:47822` and open `http://localhost:47822/`. `--no-browser` only prints the address.

## Offline checks

reqtable must stay offline and dependency-free. `tests/test_offline.py` fails if `pyproject.toml` declares a dependency, if the package imports a non-stdlib module, or if a generated report or the GUI page would load an external resource. The `offline` CI job also runs the suite with networking disabled and installs the built wheel with no package index.

## Releasing

`pyproject.toml` takes the package version from `__version__` in `reqtable/__init__.py`. To check the package locally:

```sh
uv build --out-dir /tmp/reqtable-dist
uv tool install /tmp/reqtable-dist/reqtable-*.whl
reqtable --version
```

To release:

1. Bump `__version__` in a pull request and merge it.
2. Create a **draft** GitHub release whose tag is `v` plus the version (for example `v0.2.0`), targeting `main`, with notes for the pull requests merged since the last tag. A draft does not create the tag.
3. Publish the draft. Publishing creates the tag on the current tip of `main` and starts the `publish` workflow, which builds the package and uploads it to PyPI. The workflow fails if the tag and `__version__` disagree.
4. Approve the `pypi` deployment. The environment requires the maintainer's approval before the upload runs.

An agent working through the machine account (`patrick984-bot`) can do steps 1 and 2: open the version pull request and write the draft. Only the maintainer merges, publishes the draft and approves the deployment. The `protect-release-tags` ruleset stops anyone from deleting or moving a `v*` tag, so a published tag cannot be withdrawn. This is why the agent stops at a draft.

One-time PyPI setup (trusted publishing, so no token is stored):

1. Create a PyPI account with two-factor authentication.
2. On PyPI, open Your account → Publishing, and add a pending publisher: project `reqtable`, owner `patrick984`, repository `reqtable`, workflow `publish.yml`, environment `pypi`.
3. In the GitHub repository, open Settings → Environments and create an environment named `pypi`. Optionally require your approval for deployments.

After the first release, `uv tool install reqtable` works without the git URL.

# Contributing

Bug reports, feature requests, and pull requests are welcome. Use the issue forms
to report a problem or submit a concrete feature request. Use the Q&A discussion
category for support questions and Ideas for early feature feedback. For bugs,
include reproduction steps and relevant version details.

Do not post GOG access tokens, Heroic `auth.json` files, passwords, or other
secrets. Redact personal information from logs before attaching them.

## Development setup

The CI workflow uses Node.js 22, pnpm 12, and Python 3.11.

```bash
pnpm install --frozen-lockfile
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

Run the same quality checks used in CI:

```bash
pnpm run check
pnpm run package
pnpm run test:package
```

The package command writes the installable ZIP to `out/`; generated build
artifacts should not be committed.

## Pull requests

- Keep changes focused and explain user-visible behavior in the PR description.
- Run the relevant checks above and include their results.
- Update the README or other documentation when behavior or setup changes.
- Include screenshots for UI changes when practical.

## Game compatibility reports

Update the [compatibility list](docs/COMPATIBILITY.md) through a pull request
after testing an achievement notification, not just whether the game launches.
Include the store/edition and available plugin, Heroic, Decky Loader, and
SteamOS versions. Mark results as user-reported; do not include account details,
tokens, or unredacted logs.

## Releases

For a release, update the version in `package.json` in a pull request. After it
is merged into `main`, the release workflow builds and verifies the plugin ZIP
and creates a GitHub release tagged `v<version>`. Use a version that has not
already been released; the workflow leaves an existing release unchanged.

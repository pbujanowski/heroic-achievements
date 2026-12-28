<p align="center">
  <img src="assets/icon.png" alt="Heroic Achievements logo" width="144">
</p>

<h1 align="center">Heroic Achievements</h1>

<p align="center">
  <a href="https://github.com/pbujanowski/heroic-achievements/actions/workflows/ci.yml"><img src="https://github.com/pbujanowski/heroic-achievements/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI status"></a>
  <a href="https://github.com/pbujanowski/heroic-achievements/releases/latest"><img src="https://img.shields.io/github/v/release/pbujanowski/heroic-achievements" alt="Latest release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-BSD--3--Clause-blue.svg" alt="BSD 3-Clause License"></a>
</p>

A lightweight [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader) plugin for Steam Deck that displays native Steam-style toast notifications whenever you unlock an achievement in a **GOG** game launched via [Heroic Games Launcher](https://heroicgameslauncher.com/).

## Features

- **Real-time Comet Log Monitoring:** Watches Heroic's integrated Comet runner log (`comet.log`) with minimal background overhead.
- **Rich Achievement Notifications:** Shows the achievement name, description, icon, Heroic game title, unlock progress, and global rarity. Rare achievements (under 10% of players) get a gold glow, and completing every achievement in a game triggers a special completion toast.
- **Game Achievements Panel:** Browse the active game's achievements with a circular completion ring, filters (including rare achievements), unlock dates, hidden-achievement masking, and rarity badges. The panel detects game launches and exits automatically while open.
- **Notification Preferences:** Toggle achievement toasts and their sound independently from the Quick Access Menu.
- **Localized Achievement Metadata:** Fetches achievement names, descriptions, icons, and rarity from the GOG Gameplay API using the selected plugin language (English or Polish).
- **Multi-language Support:** The plugin UI and notification text support **English** (default) and **Polish**, switchable directly from the Quick Access Menu (`...`).
- **Flatpak & Native Support:** Automatically detects Heroic Games Launcher installed via Flatpak (Discover Store) or native/AppImage paths, including game titles from Heroic's GOG library cache.
- **Offline Fallback:** If offline or if API metadata is unavailable, seamlessly falls back to the achievement name reported by Comet.

## Prerequisites

1. **Steam Deck** with [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader) installed.
2. **Heroic Games Launcher** (v2.15+ recommended) with built-in **Comet** enabled (enabled by default in [Heroic](https://heroicgameslauncher.com/)).
3. You must be logged into your **GOG** account inside Heroic Games Launcher.

## Installation

### Option A: Install from Release ZIP (Recommended)

1. Download the latest `heroic-achievements.zip` from the [Releases](../../releases) page.
2. Switch to **Gaming Mode** on your Steam Deck.
3. Open the Quick Access Menu (`...`) -> **Decky** -> **Settings** (gear icon) -> enable **Developer Mode**.
4. Go to the **Developer** tab and select **Install Plugin from ZIP**.
5. Choose the downloaded `heroic-achievements.zip` file.

### Option B: Build from Source

Requires **Node.js 22**, **pnpm 12**, and **Python 3.11**.

```bash
# Clone the repository
git clone https://github.com/pbujanowski/heroic-achievements.git
cd heroic-achievements

# Install dependencies
pnpm install

# Build and package into out/heroic-achievements.zip
pnpm run package
```

### Development Checks

Install the Python development tools and JavaScript dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
pnpm install --frozen-lockfile
```

Run the frontend lint/type checks, Python lint/type checks, unit tests, and
production bundle build with:

```bash
pnpm run check
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for pull request and release guidance.

## Releases

To publish a release, bump `package.json` to a new version in a pull request and
merge it into `main`. The release workflow builds and verifies the plugin ZIP,
then creates a GitHub release tagged `v<version>` with
`heroic-achievements.zip` attached. Existing releases for the same version
are left unchanged.

## Compatibility

See the [user-reported game compatibility list](docs/COMPATIBILITY.md). Please
include your game store and setup details when reporting a result.

## Usage & Testing

1. Launch any GOG game through Heroic Games Launcher at least once so that Heroic initializes `comet.log`.
2. Open **Heroic Achievements** in the Decky Quick Access Menu (`...`).
3. Check **Comet Log Watcher Status** for the current watcher state and active log path. Use **Refresh status** after launching a GOG game if the panel was already open.
4. Select your preferred interface **Language** (`English` or `Polski`).
5. Click **Test Achievement Notification** or **Test Completion Notification** to preview both toast styles.

### Simulating an Achievement Unlock via Terminal

You can test the full pipeline (log parsing -> GOG metadata and icon fetch -> Steam toast) by appending a sample unlock line to `comet.log` in Desktop Mode or via SSH. Append it after the plugin is running; the watcher only processes new log entries.

For **Flatpak Heroic**, append to:
```bash
echo '[2026-11-27T14:00:00Z INFO  comet::api::handlers::communication_service] Unlocking achievement EXAMPLE_1, Example achievement' >> ~/.var/app/com.heroicgameslauncher.hgl/.local/state/Heroic/logs/runners/comet.log
```

For **native Heroic**, use:
```bash
echo '[2026-11-27T14:00:00Z INFO  comet::api::handlers::communication_service] Unlocking achievement EXAMPLE_1, Example achievement' >> ~/.local/state/Heroic/logs/runners/comet.log
```

## Troubleshooting

- **Comet log not found:** Launch a GOG game through Heroic once and make sure Comet is enabled. The plugin checks the Flatpak and native log paths shown above; the detected path appears in the plugin's status section.
- **The test notification works, but achievements do not appear:** Unlock a new achievement while the plugin is running. The watcher starts at the end of the log and does not replay earlier entries. Check that Comet writes an `Unlocking achievement` line to its log.
- **A notification appears with only the fallback name or without metadata:** The plugin uses the name from Comet when GOG metadata is unavailable. Check that you are logged into GOG in Heroic and that the Deck is online.
- **The test notification does not appear:** The test button checks Decky's toast notifications independently of Comet. If it fails too, check that the plugin is running and that Decky notifications are working.

## Support and community

Use [Discussions Q&A](https://github.com/pbujanowski/heroic-achievements/discussions/categories/q-a)
for setup and troubleshooting questions. Report reproducible bugs and submit
feature requests through the [issue forms](https://github.com/pbujanowski/heroic-achievements/issues/new/choose);
use the Ideas discussion category for early feedback. For security concerns, see
[SECURITY.md](SECURITY.md). Never post GOG tokens or Heroic `auth.json` contents.

## How It Works

1. When you play a GOG game via Heroic, Heroic runs **Comet** in the background to handle GOG Galaxy SDK calls.
2. When an achievement is triggered, Comet writes `Unlocking achievement <KEY>, <NAME>` to `comet.log`.
3. The plugin's Python backend tails `comet.log`, identifies the active game's `client_id`, resolves its title from Heroic's GOG library cache, queries `gameplay.gog.com` using your local Heroic GOG token (`gog_store/auth.json`) and the selected interface language for achievement metadata, rarity, and icon URLs, and emits an event to the Decky frontend.
4. The React frontend renders a native Steam notification (`toaster.toast`) with the trophy icon, achievement details, game context, progress, rarity styling, and a special celebration when all achievements are unlocked.

## Privacy

To fetch achievement metadata, the backend reads the GOG access token from
Heroic's local `auth.json` and sends it as a bearer token directly to GOG's
`https://gameplay.gog.com` API over certificate-verified HTTPS. The plugin does
not send the token to a plugin-operated service.

## License

This project is licensed under the [BSD 3-Clause License](LICENSE), following the [Decky plugin template](https://github.com/SteamDeckHomebrew/decky-plugin-template).

# Heroic GOG Achievements (Decky Loader Plugin)

A lightweight [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader) plugin for Steam Deck that displays native Steam-style toast notifications whenever you unlock an achievement in a **GOG** game launched via [Heroic Games Launcher](https://heroicgameslauncher.com/).

## Features

- **Real-time Comet Log Monitoring:** Watches Heroic's integrated Comet runner log (`comet.log`) in real time with zero performance overhead.
- **Localized Achievement Metadata:** Fetches achievement names, descriptions, and icons from the GOG Gameplay API using the selected plugin language (English or Polish).
- **Multi-language Support:** The plugin UI and notification text support **English** (default) and **Polish**, switchable directly from the Quick Access Menu (`...`).
- **Flatpak & Native Support:** Automatically detects Heroic Games Launcher installed via Flatpak (Discover Store) or native/AppImage paths.
- **Offline Fallback:** If offline or if API metadata is unavailable, seamlessly falls back to the achievement name reported by Comet.

## Prerequisites

1. **Steam Deck** with [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader) installed.
2. **Heroic Games Launcher** (v2.15+ recommended) with built-in **Comet** enabled (enabled by default in [Heroic](https://heroicgameslauncher.com/)).
3. You must be logged into your **GOG** account inside Heroic Games Launcher.

## Installation

### Option A: Install from Release ZIP (Recommended)

1. Download the latest `heroic-gog-achievements.zip` from the [Releases](../../releases) page.
2. Switch to **Gaming Mode** on your Steam Deck.
3. Open the Quick Access Menu (`...`) -> **Decky** -> **Settings** (gear icon) -> enable **Developer Mode**.
4. Go to the **Developer** tab and select **Install Plugin from ZIP**.
5. Choose the downloaded `heroic-gog-achievements.zip` file.

### Option B: Build from Source

Requires **Node.js 22**, **pnpm 12**, and **Python 3.11**.

```bash
# Clone the repository
git clone https://github.com/pbujanowski/heroic-gog-achievements.git
cd heroic-gog-achievements

# Install dependencies
pnpm install

# Build and package into out/heroic-gog-achievements.zip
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

## Releases

To publish a release, bump the version in `package.json` in a pull request and
merge it into `main`. Use a stable version such as `0.1.0` (not `0.0.x`).
The release workflow builds and verifies the plugin ZIP, then creates a GitHub
release tagged `v<version>` with `heroic-gog-achievements.zip` attached.
Existing releases for the same version are left unchanged.

## Usage & Testing

1. Launch any GOG game through Heroic Games Launcher at least once so that Heroic initializes `comet.log`.
2. Open **Heroic GOG Achievements** in the Decky Quick Access Menu (`...`).
3. Verify under **Comet Log Watcher Status** that your `comet.log` path is detected in green.
4. Select your preferred interface **Language** (`English` or `Polski`).
5. Click **Test Achievement Notification** to preview the Steam toast notification.

### Simulating an Achievement Unlock via Terminal

You can test the full pipeline (log parsing -> GOG metadata and icon fetch -> Steam toast) by appending a sample unlock line to `comet.log` in Desktop Mode or via SSH:

```bash
echo '[2026-11-27T14:00:00Z INFO  comet::api::handlers::communication_service] Unlocking achievement EXAMPLE_1, Example achievement' >> ~/.var/app/com.heroicgameslauncher.hgl/.local/state/Heroic/logs/runners/comet.log
```

## How It Works

1. When you play a GOG game via Heroic, Heroic runs **Comet** in the background to handle GOG Galaxy SDK calls.
2. When an achievement is triggered, Comet writes `Unlocking achievement <KEY>, <NAME>` to `comet.log`.
3. The plugin's Python backend tails `comet.log`, identifies the active game's `client_id`, queries `gameplay.gog.com` using your local Heroic GOG token (`gog_store/auth.json`) and the selected interface language for achievement metadata and icon URLs, and emits an event to the Decky frontend.
4. The React frontend renders a native Steam notification (`toaster.toast`) with the trophy icon, achievement title, and description.

## Privacy

To fetch achievement metadata, the backend reads the GOG access token from
Heroic's local `auth.json` and sends it as a bearer token directly to GOG's
`https://gameplay.gog.com` API over certificate-verified HTTPS. The plugin does
not send the token to a plugin-operated service.

## License

This project is licensed under the [BSD 3-Clause License](LICENSE), following the [Decky plugin template](https://github.com/SteamDeckHomebrew/decky-plugin-template).

# Native Linux port (Stremio 1.3.1)

The native port extends Stremio's GTK Linux shell instead of using Windows DLLs or a separate add-on. Native MPV events supply the playback clock, and the current Stremio web frontend supplies the loaded title and artwork.

## Supported release

- Stremio Linux shell **v1.3.1** (`210b217641089ee248b68d52742b43c9bc59d8cd`).
- Stremio streaming server **v4.23.0**, as specified by that release.
- Native Linux builds with GTK4 >= 4.20, libadwaita >= 1.8, WebKitGTK 6.0 >= 2.52, libmpv and libepoxy.

The installer builds a separate native executable, **not a replacement for the existing Flathub installation**. It does not modify Flatpak files or copy account credentials. Quit the Flatpak and any third-party RPC companion before launching the native build so they do not compete for the same application ID, streaming server or Discord activity. Sign into Stremio normally if prompted.

This patch is deliberately pinned to the stable release. Future Stremio releases require a compatibility check and possibly another rebase.

## Install

On CachyOS or Arch, install the required packages using a fully up-to-date system:

```sh
sudo pacman -S --needed base-devel git nodejs pkgconf gtk4 libadwaita webkitgtk-6.0 mpv libepoxy gettext glib2 curl
```

Rust and Cargo are required too; if you do not already have them through Rustup or a distribution package, install `rust`:

```sh
sudo pacman -S --needed rust
```

The installer never runs sudo or upgrades the operating system.

```sh
git clone https://github.com/hhejab/StremioDiscordRichPresence.git
cd StremioDiscordRichPresence
python3 linux/install.py --install-desktop
```

The installer clones the exact supported release under `~/.local/opt/stremio-rpc-linux/v1.3.1`, applies the patch, runs JavaScript and Rust tests, downloads the release's streaming server using the upstream build script, compiles Stremio and installs the separate **Stremio (Rich Presence)** launcher. The first release build can take several minutes and several GiB of disk space.

Open Discord Desktop, launch **Stremio (Rich Presence)**, and enable Discord Rich Presence in Stremio settings if the current web frontend exposes that preference. The port reports asynchronous connection status to the frontend. Play a movie or episode to see the activity.

If you explicitly want Rich Presence to connect on launch regardless of whether the web frontend sends a connect request, use:

```sh
python3 linux/install.py --install-desktop --auto-rpc
```

The generated launcher sets `STREMIO_DISCORD_AUTO=1`; the default is off, so a frontend connect request is required. An explicit frontend disconnect still disables the connection for that session. To override the default public Discord application ID, set `STREMIO_DISCORD_CLIENT_ID` in the launch environment. The app name on Discord is determined by that application's registered name, not by the KDE launcher.

### Existing source checkout

```sh
git clone --branch v1.3.1 --single-branch https://github.com/Stremio/stremio-linux-shell.git
python3 linux/install.py --source stremio-linux-shell --check-only
python3 linux/install.py --source stremio-linux-shell --install-desktop
```

The installer refuses unknown revisions and unrelated local edits before applying a patch. An already-applied patch can be rebuilt. Add `--offline` only after a successful online build has cached the locked dependencies and matching server. The installer supplies absolute paths to the release's `target/server/server.js`, `target/schemas`, and `target/locale`, and preserves the upstream OpenGL GTK renderer setting.

## Rich Presence behavior

- Uses existing Stremio metadata, with no separate metadata API key or additional network fetch.
- Movie/series titles, episode names and numbers, poster and episode artwork when supplied by the selected addon.
- Start and end timestamps based on native MPV position and duration, adjusted on seek or playback-speed changes.
- Removes running timestamps during pause, seeking or buffering; the paused card includes the known position and total duration.
- Refreshes on reconnect, clears stale activity when playback ends, and avoids duplicate updates from MPV's frequent clock events.
- IMDb and Stremio Web links when supported media identifiers are available.

Discord controls how timestamps, activity type, artwork and links are displayed; the exact visual layout can vary between Discord versions. External-player playback is not supported.

## Rollback

Keep the original Flatpak installation as a fallback. Fully quit the native build and launch the original Flatpak normally. To remove just the generated launcher:

```sh
rm ~/.local/share/applications/stremio-rpc-linux.desktop
```

If an earlier launcher was backed up as `.desktop.previous`, restore it instead. Before compiling, the installer also copies an existing native executable to `target/release/stremio-linux-shell.before-linux-rpc-<timestamp>`; it restores that executable automatically if a new build fails.

To remove source modifications from a checkout where this exact patch was applied:

```sh
git -C /path/to/stremio-linux-shell apply --reverse --check /path/to/linux/stremio-linux-shell.patch
git -C /path/to/stremio-linux-shell apply --reverse /path/to/linux/stremio-linux-shell.patch
```

The reverse check must succeed before reversing the patch. Save any later edits first.

## Validation

```sh
node --test linux/tests/metadata.test.js
python3 -m unittest discover -s linux/tests -p 'test_*.py'
python3 linux/install.py --source /path/to/stremio-linux-shell --check-only
# The installer runs cargo test and cargo build with the release lockfile.
python3 linux/install.py --source /path/to/stremio-linux-shell
# Requires an active X11 display (or Xvfb), ffmpeg and dbus-run-session.
python3 linux/tests/smoke.py --source /path/to/stremio-linux-shell
```

The update to v1.3.1 has passed forward/reverse patch checks against the release source, six metadata bridge tests and three installer tests. The Rust regression suite includes lifecycle, connection opt-in/retry, pause timing, artwork, seek/speed changes, buffering, deduplication and invalid inputs. A native Rust build and GTK/MPV/Discord runtime smoke test must still be run on a machine with the required toolchain and display before claiming full runtime compatibility. The older v1.2.2 port had been tested with a simulated Discord socket on CachyOS; those results are not a substitute for testing this release.

## Attribution and license

The Windows implementation and card design originate from [Loukious](https://github.com/Loukious/StremioDiscordRichPresence). The Linux integration extends the existing Stremio Linux shell's Discord module. Both upstream projects use GPLv3; the original license is retained in `../LICENSE.txt`. This is a community fork, not an official Stremio or Discord release.

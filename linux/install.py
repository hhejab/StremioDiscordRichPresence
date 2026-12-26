#!/usr/bin/env python3
"""Build the Linux Rich Presence port for the supported Stremio stable release."""
import argparse
import datetime
import os
from pathlib import Path
import shutil
import subprocess
import sys

VERSION = '1.3.1'
PIN = '210b217641089ee248b68d52742b43c9bc59d8cd'
UPSTREAM = 'https://github.com/Stremio/stremio-linux-shell.git'
PACKAGE = Path(__file__).resolve().parent


def run(args, cwd=None, capture=False, check=True, env=None):
    return subprocess.run(args, cwd=cwd, check=check, text=True, env=env,
                          stdout=subprocess.PIPE if capture else None,
                          stderr=subprocess.PIPE if capture else None)


def desktop_argument(value):
    if '\n' in value or '\r' in value:
        raise ValueError('Desktop paths cannot contain newlines')
    value = value.replace('%', '%%').replace('\\', '\\\\').replace('"', '\\"').replace('`', '\\`').replace('$', '\\$')
    return '"' + value + '"'


def managed_source():
    return Path.home() / '.local/opt/stremio-rpc-linux' / ('v' + VERSION)


def runtime_environment(source):
    target = source / 'target'
    return {
        'SERVER_PATH': str(target / 'server/server.js'),
        'GSETTINGS_SCHEMA_DIR': str(target / 'schemas'),
        'GETTEXT_DIR': str(target / 'locale'),
        'GSK_RENDERER': 'opengl',
    }


def build_environment(source):
    return {
        **os.environ, **runtime_environment(source),
        'CARGO_TARGET_DIR': str(source / 'target'),
    }


def desktop_text(source, auto_rpc=False):
    binary = source / 'target/release/stremio-linux-shell'
    icon = source / 'data/icons/com.stremio.Stremio.svg'
    env = ' '.join(desktop_argument(f'{key}={value}')
                   for key, value in {**runtime_environment(source), 'STREMIO_DISCORD_AUTO': '1' if auto_rpc else '0'}.items())
    return ('[Desktop Entry]\nName=Stremio (Rich Presence)\n'
            'Comment=Native Stremio with Discord Rich Presence\n'
            'Exec=env ' + env + ' ' + desktop_argument(str(binary)) + '\n'
            'Icon=' + str(icon) + '\n'
            'Type=Application\nTerminal=false\nCategories=AudioVideo;Video;Player;\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, help='Existing Stremio checkout (default: managed versioned checkout in ~/.local/opt)')
    parser.add_argument('--check-only', action='store_true', help='Check an existing checkout without changing files')
    parser.add_argument('--offline', action='store_true', help='Use cached Rust dependencies and cached matching server')
    parser.add_argument('--install-desktop', action='store_true', help='Add a separate Stremio (Rich Presence) launcher')
    parser.add_argument('--auto-rpc', action='store_true', help='Opt in to automatic RPC at launch (desktop entry only)')
    args = parser.parse_args()
    source = (args.source or managed_source()).expanduser().resolve()
    patch = PACKAGE / 'stremio-linux-shell.patch'
    if not patch.is_file():
        parser.error('Missing bundled patch')
    if not shutil.which('git'):
        parser.error('Missing build dependency: git')
    if not args.check_only:
        for command in ['cargo', 'rustc', 'node', 'pkg-config', 'msgfmt', 'glib-compile-schemas', 'curl']:
            if not shutil.which(command):
                parser.error(f'Missing build dependency: {command}')
        # Match the release Cargo features (GTK 4.20, libadwaita 1.8, WebKit 2.52).
        for package, version in [('gtk4', '4.20'), ('libadwaita-1', '1.8'), ('webkitgtk-6.0', '2.52')]:
            if run(['pkg-config', '--atleast-version=' + version, package], check=False).returncode:
                parser.error(f'Missing or outdated {package}; requires >= {version}')
        for package in ['mpv', 'epoxy']:
            if run(['pkg-config', '--exists', package], check=False).returncode:
                parser.error(f'Missing library: {package}')
    if not source.exists() and args.source is None and not args.check_only and not args.offline:
        source.parent.mkdir(parents=True, exist_ok=True)
        run(['git', 'clone', '--depth', '1', '--single-branch', '--branch', 'v' + VERSION,
             UPSTREAM, str(source)])
    if not (source / 'Cargo.toml').is_file() or not (source / '.git').exists():
        parser.error(f'Expected a Stremio git checkout at {source}')
    head = run(['git', 'rev-parse', 'HEAD'], source, capture=True).stdout.strip()
    if head != PIN:
        parser.error(f'Unsupported source revision {head}; expected Stremio v{VERSION} ({PIN}). No source changes made.')
    applied = run(['git', 'apply', '--reverse', '--check', str(patch)], source, capture=True, check=False).returncode == 0
    if not applied:
        if run(['git', 'status', '--porcelain'], source, capture=True).stdout.strip():
            parser.error('Source has local changes. Commit or save them before applying this port.')
        run(['git', 'apply', '--check', str(patch)], source)
    if args.check_only:
        print(f'Compatible with Stremio v{VERSION}: patch already applied.' if applied
              else f'Compatible with Stremio v{VERSION}: patch can be applied safely.')
        return

    env = build_environment(source)
    server = Path(env['SERVER_PATH'])
    if args.offline:
        # Upstream build.rs skips downloading with the offline-build feature.
        version_file = server.with_suffix('.version')
        if not server.is_file() or not version_file.is_file() or version_file.read_text().strip() != 'v4.23.0':
            parser.error('Offline mode requires the cached Stremio v4.23.0 server.js and server.version. Run an online build first.')
    if not applied:
        run(['git', 'apply', str(patch)], source)
    binary = source / 'target/release/stremio-linux-shell'
    backup = None
    if binary.exists():
        stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
        backup = binary.with_name(binary.name + '.before-linux-rpc-' + stamp)
        shutil.copy2(binary, backup)
        print('Working executable preserved:', backup)
    options = ['--release', '--locked'] + (['--offline', '--features', 'offline-build'] if args.offline else [])
    try:
        run(['node', '--test', str(PACKAGE / 'tests/metadata.test.js')])
        run(['cargo', 'test', *options], source, env=env)
        run(['cargo', 'build', *options], source, env=env)
        for artifact in [binary, server, source / 'target/schemas/gschemas.compiled']:
            if not artifact.is_file():
                raise ValueError(f'Expected build artifact is missing: {artifact}')
    except (subprocess.CalledProcessError, ValueError):
        if backup:
            shutil.copy2(backup, binary)
            print('Restored previous executable:', binary, file=sys.stderr)
        raise
    if args.install_desktop:
        data = Path(os.environ.get('XDG_DATA_HOME', str(Path.home() / '.local/share')))
        applications = data / 'applications'
        applications.mkdir(parents=True, exist_ok=True)
        entry = applications / 'stremio-rpc-linux.desktop'
        if entry.exists():
            shutil.copy2(entry, entry.with_suffix('.desktop.previous'))
        temporary = entry.with_suffix('.desktop.tmp')
        temporary.write_text(desktop_text(source, args.auto_rpc))
        temporary.replace(entry)
        print('Launcher installed:', entry)
    print('Build ready:', binary)
    print('Launch using the generated desktop entry, or from the source directory with cargo run --release.')


if __name__ == '__main__':
    try:
        main()
    except (subprocess.CalledProcessError, ValueError, OSError) as error:
        print('Build stopped:', error, file=sys.stderr)
        sys.exit(1)

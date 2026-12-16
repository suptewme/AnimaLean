"""Command-line interface for AnimaLean.

The same conversion engine used by the GUI is exposed here so scripts, Git
hooks and CI pipelines can compress assets without opening a window.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .batch import find_duplicates
from .domain import AnimaLeanError, ExportSettings
from .domain.catalogue import TARGET_FORMATS
from .engine import convert_file, profile_of


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="animalens", description="Convert animations into lightweight assets.")
    parser.add_argument("--version", action="version", version=f"AnimaLean {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    convert = sub.add_parser("convert", help="Convert one or more files")
    convert.add_argument("inputs", nargs="+", type=Path)
    convert.add_argument("-t", "--target", choices=sorted(TARGET_FORMATS), default="tgs")
    convert.add_argument("-o", "--output", type=Path, default=Path("output"))
    convert.add_argument("--size", type=int, default=128, help="frame edge length in pixels")
    convert.add_argument("--frames", type=int, default=20, help="maximum frames to keep")
    convert.add_argument("--delay", type=int, default=50, help="frame delay in milliseconds")
    convert.add_argument("--quality", choices=["minimal", "balanced", "high"], default="minimal")
    convert.add_argument("--json", action="store_true", help="print a machine-readable summary")

    check = sub.add_parser("check", help="Validate inputs and report the available targets")
    check.add_argument("inputs", nargs="+", type=Path)

    duplicates = sub.add_parser("duplicates", help="Find files with identical content")
    duplicates.add_argument("inputs", nargs="+", type=Path)

    info = sub.add_parser("info", help="Show version and the active processing engine")
    info.add_argument("--json", action="store_true")

    return parser


def _settings(args: argparse.Namespace) -> ExportSettings:
    return ExportSettings(frame_size=args.size, max_frames=args.frames, delay_ms=args.delay, quality=args.quality)


def _say(message: str) -> None:
    """Write ``message`` without crashing on legacy Windows consoles."""
    stream = sys.stdout
    encoding = getattr(stream, "encoding", None) or "utf-8"
    try:
        stream.write(message + "\n")
        stream.flush()
    except UnicodeEncodeError:
        safe = message.encode(encoding, errors="replace").decode(encoding, errors="replace")
        stream.write(safe + "\n")


def _cmd_convert(args: argparse.Namespace) -> int:
    settings = _settings(args)
    args.output.mkdir(parents=True, exist_ok=True)
    summary = []
    failures = 0
    for source in args.inputs:
        try:
            result = convert_file(str(source), settings, output_dir=str(args.output), target=args.target)
            summary.append({"source": str(source), "outputs": result.outputs, "bytes": result.total_bytes})
        except (AnimaLeanError, OSError) as exc:
            failures += 1
            summary.append({"source": str(source), "error": str(exc)})
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        for entry in summary:
            if "error" in entry:
                _say(f"  [FAIL] {entry['source']}: {entry['error']}")
            else:
                _say(f"  [ OK ] {entry['source']} -> {len(entry['outputs'])} file(s), {entry['bytes']} bytes")
    return 1 if failures else 0


def _cmd_check(args: argparse.Namespace) -> int:
    from .domain.matrix import supported_targets

    failed = 0
    for source in args.inputs:
        try:
            profile = profile_of(str(source))
        except (AnimaLeanError, OSError) as exc:
            failed += 1
            _say(f"  [FAIL] {source}: {exc}")
            continue
        names = ", ".join(t.key for t in supported_targets(profile))
        _say(f"  [ OK ] {source}: {profile.describe()} | {names}")
    return 1 if failed else 0


def _cmd_duplicates(args: argparse.Namespace) -> int:
    groups = find_duplicates([str(p) for p in args.inputs])
    if not groups:
        _say("No duplicates found.")
        return 0
    for paths in groups.values():
        _say("  duplicate group:")
        for path in paths:
            _say(f"    - {path}")
    return 0


def _cmd_info(args: argparse.Namespace) -> int:
    from . import __version__ as package_version
    from . import accel

    engine = accel.engine_info()
    payload = {"version": package_version, "engine": engine["backend"], "native_version": engine["version"]}
    if args.json:
        print(json.dumps(payload))
    else:
        _say(f"AnimaLean {payload['version']}")
        _say(f"engine : {payload['engine']}" + (f" (core {payload['native_version']})" if engine["native"] else ""))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    handlers = {
        "convert": _cmd_convert,
        "check": _cmd_check,
        "duplicates": _cmd_duplicates,
        "info": _cmd_info,
    }
    try:
        return handlers[args.command](args)
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    main()

"""A local MCP server that rings a bell through the speakers.

Use it to get an audible nudge when Claude finishes a task or needs a human.

Four sounds are available (id — name):

- ``beep``      — Retro Beep: harsh 90s PC-speaker square-wave beep
- ``ding``      — Ding: single soft struck-bell tone
- ``ding-ding`` — Double Ding: two struck-bell tones in a row
- ``warning``   — Warning Alarm: urgent alternating two-tone alarm

The default sound (used when a tool call doesn't specify one) can be preset
with the ``BELL_DEFAULT_SOUND`` environment variable. It can always be
overridden per call by passing the ``sound`` argument.
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess

from mcp.server.fastmcp import FastMCP

from . import sounds

mcp = FastMCP("bell")


def _default_sound() -> str:
    """Resolve the preset default bell, falling back to 'ding'."""
    choice = os.environ.get("BELL_DEFAULT_SOUND", "ding").strip().lower()
    return choice if choice in sounds.BELLS else "ding"


def _player_command(wav_path: str) -> list[str] | None:
    """Pick a platform-appropriate command to play a WAV file."""
    system = platform.system()
    if system == "Darwin" and shutil.which("afplay"):
        return ["afplay", wav_path]
    if system == "Windows":
        # PowerShell SoundPlayer; plays synchronously.
        ps = (
            f"(New-Object Media.SoundPlayer '{wav_path}').PlaySync();"
        )
        return ["powershell", "-NoProfile", "-Command", ps]
    # Linux / other: try common CLI players in order of preference.
    for cmd in ("paplay", "aplay", "ffplay"):
        if shutil.which(cmd):
            if cmd == "ffplay":
                return ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", wav_path]
            return [cmd, wav_path]
    return None


def _play(name: str) -> None:
    """Play the bell WAV synchronously, raising on failure."""
    sounds.ensure_assets()
    wav_path = str(sounds.path_for(name))
    cmd = _player_command(wav_path)
    if cmd is None:
        raise RuntimeError(
            "No audio player found. Install one of: afplay (macOS), "
            "paplay/aplay/ffplay (Linux), or run on Windows with PowerShell."
        )
    subprocess.run(cmd, check=True, capture_output=True)


@mcp.tool()
def ring_bell(sound: str | None = None, message: str | None = None) -> str:
    """Ring a bell through the speakers to alert the human.

    Call this when a task is complete or when you need the human's attention.

    Args:
        sound: Which bell to ring. One of:
            - "beep"      (Retro Beep): harsh 90s PC-speaker beep
            - "ding"      (Ding): single soft bell tone
            - "ding-ding" (Double Ding): two bell tones in a row
            - "warning"   (Warning Alarm): urgent alternating two-tone alarm
            If omitted, the preset default (BELL_DEFAULT_SOUND, else "ding")
            is used.
        message: Optional note about why the bell is ringing (e.g. "build
            finished", "need your input"). Returned in the confirmation.
    """
    name = (sound or _default_sound()).strip().lower()
    if name not in sounds.BELLS:
        available = ", ".join(sounds.BELLS)
        raise ValueError(
            f"Unknown sound {name!r}. Choose one of: {available}."
        )

    _play(name)

    _, title, description = sounds.BELLS[name]
    confirmation = f"🔔 Rang '{name}' — {title} ({description})."
    if message:
        confirmation += f" — {message}"
    return confirmation


@mcp.tool()
def list_bells() -> str:
    """List the available bell sounds (id, name, description) and the default."""
    default = _default_sound()
    lines = ["Available bells:"]
    for name, (_, title, description) in sounds.BELLS.items():
        marker = "  (default)" if name == default else ""
        lines.append(f"- {name} — {title}: {description}{marker}")
    return "\n".join(lines)


def main() -> None:
    sounds.ensure_assets()
    mcp.run()


if __name__ == "__main__":
    main()

"""Procedural sound generation for the bell MCP server.

Generates four short WAV files using only the Python standard library:

- ``beep``      : a harsh 90s-PC-speaker style square-wave beep
- ``ding``      : a single, pleasant struck-bell tone
- ``ding-ding`` : two struck-bell tones in quick succession
- ``warning``   : an urgent alternating two-tone alarm

The WAVs are written next to this module under ``assets/`` and regenerated
only when missing, so playback at runtime is just a file read.
"""

from __future__ import annotations

import math
import struct
import wave
from pathlib import Path

SAMPLE_RATE = 44_100
AMPLITUDE = 0.6  # peak amplitude as a fraction of full scale (avoid clipping)

ASSETS_DIR = Path(__file__).resolve().parent / "assets"

# Public catalogue: id -> (filename, display name, human description).
BELLS: dict[str, tuple[str, str, str]] = {
    "beep": (
        "beep.wav",
        "Retro Beep",
        "Harsh 90s PC-speaker square-wave beep",
    ),
    "ding": (
        "ding.wav",
        "Ding",
        "Single soft struck-bell 'ding'",
    ),
    "ding-ding": (
        "ding-ding.wav",
        "Double Ding",
        "Double struck-bell 'ding ding'",
    ),
    "warning": (
        "warning.wav",
        "Warning Alarm",
        "Urgent alternating two-tone alarm",
    ),
}


def _write_wav(path: Path, samples: list[float]) -> None:
    """Write mono 16-bit PCM samples (floats in [-1, 1]) to a WAV file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    frames = bytearray()
    for s in samples:
        clamped = max(-1.0, min(1.0, s))
        frames += struct.pack("<h", int(clamped * 32767))
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(bytes(frames))


def _fade(samples: list[float], fade_ms: float = 4.0) -> list[float]:
    """Apply a tiny linear fade in/out to kill clicks at the edges."""
    n = int(SAMPLE_RATE * fade_ms / 1000)
    n = min(n, len(samples) // 2)
    for i in range(n):
        g = i / n
        samples[i] *= g
        samples[-1 - i] *= g
    return samples


def _square_beep(freq: float, duration: float) -> list[float]:
    """A gritty square wave — the classic PC-speaker / BIOS beep timbre."""
    total = int(SAMPLE_RATE * duration)
    out: list[float] = []
    period = SAMPLE_RATE / freq
    for i in range(total):
        # +/- square wave
        value = 1.0 if (i % period) < (period / 2) else -1.0
        out.append(value * AMPLITUDE)
    return _fade(out, fade_ms=2.0)


def _bell(freq: float, duration: float, decay: float = 6.0) -> list[float]:
    """A struck-bell tone via additive synthesis of inharmonic partials.

    Real bells have slightly inharmonic overtones and an exponential decay,
    which is what gives the warm 'ding' rather than a flat sine beep.
    """
    total = int(SAMPLE_RATE * duration)
    # (relative frequency, relative amplitude) partials of a struck metal bell.
    partials = [
        (1.00, 1.00),
        (2.01, 0.55),
        (2.99, 0.33),
        (4.21, 0.20),
        (5.43, 0.12),
    ]
    out: list[float] = []
    for i in range(total):
        t = i / SAMPLE_RATE
        env = math.exp(-decay * t)
        sample = 0.0
        for rel_f, rel_a in partials:
            sample += rel_a * math.sin(2 * math.pi * freq * rel_f * t)
        out.append(sample * env)
    # Normalise so the summed partials don't clip, then scale to target level.
    peak = max((abs(s) for s in out), default=1.0) or 1.0
    out = [s / peak * AMPLITUDE for s in out]
    return _fade(out, fade_ms=3.0)


def _square_tone(freq: float, duration: float, level: float = AMPLITUDE) -> list[float]:
    """A single square-wave tone (no edge fade — for chaining inside alarms)."""
    total = int(SAMPLE_RATE * duration)
    period = SAMPLE_RATE / freq
    return [(level if (i % period) < (period / 2) else -level) for i in range(total)]


def _silence(duration: float) -> list[float]:
    return [0.0] * int(SAMPLE_RATE * duration)


def _build_beep() -> list[float]:
    # ~1kHz square wave, short and assertive, like a 90s error beep.
    return _square_beep(freq=1000.0, duration=0.18)


def _build_ding() -> list[float]:
    return _bell(freq=880.0, duration=1.1)


def _build_ding_ding() -> list[float]:
    one = _bell(freq=880.0, duration=0.55, decay=9.0)
    return one + _silence(0.06) + _build_ding()


def _build_warning() -> list[float]:
    # Urgent two-tone alarm: alternate high/low square tones a few times,
    # like a klaxon / emergency alert.
    high, low = 1046.0, 660.0  # C6 <-> ~E5
    on, gap = 0.13, 0.05
    out: list[float] = []
    for _ in range(3):
        out += _square_tone(high, on, level=AMPLITUDE)
        out += _silence(gap)
        out += _square_tone(low, on, level=AMPLITUDE)
        out += _silence(gap)
    return _fade(out, fade_ms=3.0)


_BUILDERS = {
    "beep": _build_beep,
    "ding": _build_ding,
    "ding-ding": _build_ding_ding,
    "warning": _build_warning,
}


def path_for(name: str) -> Path:
    """Return the WAV path for a bell id (no existence guarantee)."""
    filename, _, _ = BELLS[name]
    return ASSETS_DIR / filename


def generate(force: bool = False) -> None:
    """Generate any missing WAV files (or all, when ``force`` is True)."""
    for name, builder in _BUILDERS.items():
        out = path_for(name)
        if force or not out.exists():
            _write_wav(out, builder())


def ensure_assets() -> None:
    """Make sure all bell WAVs exist on disk before playback."""
    generate(force=False)


if __name__ == "__main__":
    generate(force=True)
    for name in BELLS:
        print(f"wrote {path_for(name)}")

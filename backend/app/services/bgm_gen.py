from __future__ import annotations

import math
import struct
import wave
from pathlib import Path
from typing import Dict, List

from ..config import BGM_DIR, DEFAULT_BGM_META


def _synth_pentatonic_wav(
    target: Path,
    frequencies: List[List[float]],
    duration_sec: int = 45,
    sample_rate: int = 44100,
    chord_sec: float = 4.5,
    brightness: float = 0.25,
    pluck_decay: float = 0.85,
):
    """Generate a gentle, royalty-free Eastern pentatonic ambient WAV bed."""
    total_frames = duration_sec * sample_rate
    fade_samples = int(2.0 * sample_rate)
    chord_samples = int(chord_sec * sample_rate)

    with wave.open(str(target), "w") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)

        chunk_size = 4096
        buf = bytearray()
        two_pi = 2.0 * math.pi

        for i in range(total_frames):
            t = i / sample_rate
            chord_idx = int(i // chord_samples) % len(frequencies)
            pos_in_chord = (i % chord_samples) / chord_samples
            chord = frequencies[chord_idx]

            # Smooth breathing chord envelope
            chord_env = math.sin(math.pi * pos_in_chord) ** 0.7

            # Plucked guqin-like accent every 1.5s using pentatonic tones
            note_period = 1.5
            note_phase = t % note_period
            note_idx = int(t // note_period) % len(chord)
            melody_freq = chord[note_idx] * (2.0 if note_idx % 2 == 1 else 1.0)
            pluck_env = math.exp(-note_phase * pluck_decay * 2.2) * (1.0 - math.exp(-note_phase * 40.0))

            pad_l = 0.0
            pad_r = 0.0
            for idx, f in enumerate(chord):
                detune = 1.0 + (idx - 1) * 0.0018
                base = math.sin(two_pi * f * t) + brightness * 0.32 * math.sin(two_pi * f * 2.0 * t)
                if idx % 2 == 0:
                    pad_l += base * 0.22
                    pad_r += base * 0.17
                else:
                    pad_l += base * 0.17
                    pad_r += base * 0.22

            melody = (
                math.sin(two_pi * melody_freq * t)
                + 0.28 * math.sin(two_pi * melody_freq * 2.0 * t) * math.exp(-note_phase * 3.0)
                + 0.10 * math.sin(two_pi * melody_freq * 3.0 * t) * math.exp(-note_phase * 5.0)
            ) * pluck_env * 0.28

            # Global fade in / out for seamless looping
            global_env = 1.0
            if i < fade_samples:
                global_env = i / fade_samples
            elif i > total_frames - fade_samples:
                global_env = (total_frames - i) / fade_samples

            sample_l = (pad_l * chord_env * 0.55 + melody * 0.85) * global_env * 0.42
            sample_r = (pad_r * chord_env * 0.55 + melody * 0.95) * global_env * 0.42

            int_l = max(-32767, min(32767, int(sample_l * 32767)))
            int_r = max(-32767, min(32767, int(sample_r * 32767)))
            buf += struct.pack("<hh", int_l, int_r)

            if len(buf) >= chunk_size * 4:
                wf.writeframes(buf)
                buf.clear()
        if buf:
            wf.writeframes(buf)


def ensure_bgm_tracks() -> List[Dict]:
    """Ensure the 3 built-in Eastern ambient BGM tracks exist."""
    presets = {
        # Chinese D-pentatonic & A-pentatonic warm harmonies
        "guqin_zen.wav": {
            "freqs": [
                [146.83, 220.00, 293.66],  # D3 A3 D4
                [164.81, 220.00, 329.63],  # E3 A3 E4
                [196.00, 246.94, 293.66],  # G3 B3 D4
                [146.83, 196.00, 293.66],  # D3 G3 D4
            ],
            "chord_sec": 5.6,
            "brightness": 0.18,
            "pluck_decay": 0.75,
        },
        "guofeng_flute.wav": {
            "freqs": [
                [261.63, 329.63, 392.00],  # C4 E4 G4
                [220.00, 293.66, 392.00],  # A3 D4 G4
                [293.66, 329.63, 440.00],  # D4 E4 A4
                [196.00, 261.63, 329.63],  # G3 C4 E4
            ],
            "chord_sec": 4.5,
            "brightness": 0.30,
            "pluck_decay": 0.95,
        },
        "warm_study.wav": {
            "freqs": [
                [174.61, 220.00, 261.63],  # F3 A3 C4
                [146.83, 220.00, 329.63],  # D3 A3 E4
                [196.00, 246.94, 329.63],  # G3 B3 E4
                [130.81, 196.00, 261.63],  # C3 G3 C4
            ],
            "chord_sec": 5.0,
            "brightness": 0.22,
            "pluck_decay": 0.85,
        },
    }

    BGM_DIR.mkdir(parents=True, exist_ok=True)
    for meta in DEFAULT_BGM_META:
        path = BGM_DIR / meta["filename"]
        if not path.exists() or path.stat().st_size < 10000:
            cfg = presets[meta["filename"]]
            _synth_pentatonic_wav(
                path,
                frequencies=cfg["freqs"],
                duration_sec=36,
                sample_rate=44100,
                chord_sec=cfg["chord_sec"],
                brightness=cfg["brightness"],
                pluck_decay=cfg["pluck_decay"],
            )
    return list_bgm_tracks()


def list_bgm_tracks() -> List[Dict]:
    tracks = []
    known = {m["filename"]: m for m in DEFAULT_BGM_META}
    for f in sorted(BGM_DIR.iterdir()):
        if f.suffix.lower() not in (".wav", ".mp3", ".m4a"):
            continue
        meta = known.get(f.name)
        tracks.append({
            "id": meta["id"] if meta else f.stem,
            "filename": f.name,
            "label": meta["label"] if meta else f.stem,
            "mood": meta["mood"] if meta else "自定义配乐",
            "is_builtin": bool(meta),
            "url": f"/media/bgm/{f.name}",
            "size_bytes": f.stat().st_size,
        })
    return tracks

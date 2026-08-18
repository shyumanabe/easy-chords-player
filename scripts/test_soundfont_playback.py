"""Manual smoke test: play a single piano note through fluidsynth.

Run with: uv run python scripts/test_soundfont_playback.py
Confirms the native fluidsynth library, pyfluidsynth binding, and the
downloaded SoundFont are all wired up correctly and audible.
"""

from __future__ import annotations

import time
from pathlib import Path

import fluidsynth

SOUNDFONT_PATH = Path(__file__).resolve().parent.parent / "assets" / "soundfonts" / "FluidR3_GM_GS.sf2"
ACOUSTIC_GRAND_PIANO = 0
MIDDLE_C = 60


def main() -> None:
    if not SOUNDFONT_PATH.exists():
        raise FileNotFoundError(
            f"SoundFont not found at {SOUNDFONT_PATH}. Run scripts/download_soundfont.py first."
        )

    synth = fluidsynth.Synth()
    synth.start(driver="coreaudio")

    sfid = synth.sfload(str(SOUNDFONT_PATH))
    synth.program_select(0, sfid, 0, ACOUSTIC_GRAND_PIANO)

    print("Playing middle C on Acoustic Grand Piano...")
    synth.noteon(0, MIDDLE_C, 100)
    time.sleep(1.0)
    synth.noteoff(0, MIDDLE_C)

    # Let the natural decay tail ring out before tearing down.
    time.sleep(2.0)

    synth.delete()
    print("Done.")


if __name__ == "__main__":
    main()

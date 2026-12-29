"""Write the steady 1 kHz home-test tone used on a loose effects-return transformer."""
from array import array
from math import cos, pi, sin, tau
from pathlib import Path
import sys
import wave


OUTPUT = Path(__file__).resolve().parents[1] / "simulation" / "mable-1khz.wav"
SAMPLE_RATE = 24_000
FREQUENCY = 1_000
SECONDS = 60
FADE_FRAMES = SAMPLE_RATE // 50  # 20 ms
PEAK = 16_384                    # half of digital full scale


def write_tone(path):
    frames = SAMPLE_RATE * SECONDS
    cycle_length, remainder = divmod(SAMPLE_RATE, FREQUENCY)
    if remainder:
        raise ValueError("The tone must have an integer number of samples per cycle")
    cycle = array("h", (round(PEAK * sin(tau * i / cycle_length)) for i in range(cycle_length)))
    samples = cycle * (frames // cycle_length)
    for i in range(FADE_FRAMES):
        scale = (1 - cos(pi * i / (FADE_FRAMES - 1))) / 2
        samples[i] = round(samples[i] * scale)
        samples[-1 - i] = round(samples[-1 - i] * scale)
    if sys.byteorder != "little":
        samples.byteswap()
    with wave.open(str(path), "wb") as audio:
        audio.setparams((1, 2, SAMPLE_RATE, frames, "NONE", "not compressed"))
        audio.writeframes(samples.tobytes())


if __name__ == "__main__":
    write_tone(OUTPUT)

"""Optional offline sound design. No system audio input or playback."""

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.ndimage import gaussian_filter1d
from scipy.signal import butter, sosfilt

RATE = 32000


def sound(fps, t, cars, wav):
    rng = np.random.default_rng(42)
    grid = np.arange(round(len(t) * RATE / fps)) / RATE
    n = len(grid)

    def band(lo, hi, count=n):
        filt = butter(2, [lo, hi], btype="bandpass", fs=RATE, output="sos")
        y = sosfilt(filt, rng.standard_normal(count))
        return y / y.std()

    def interp(curve):
        return np.interp(grid, t, curve)

    # Soft tyre noise with a shared low component and different reflections.
    vehicle = cars[:, 0]
    speed = gaussian_filter1d(vehicle[:, 3], fps * 0.18)
    rolling = interp(speed / 10)
    load = interp(np.clip(gaussian_filter1d(np.gradient(speed) * fps, 5), 0, 2) / 2)
    road = (0.011 + 0.034 * rolling) * band(55, 190)
    road += rolling * (0.018 * band(190, 600) + 0.009 * band(680, 1600))
    # A modest four-stroke note. Estimate engine rate from travel and load.
    gear = 1
    rpm = []
    for v in speed:
        if (gear == 1 and v > 5.9) or (gear == 2 and v > 9.4):
            gear += 1
        if (gear == 3 and v < 7.7) or (gear == 2 and v < 4.1):
            gear -= 1
        rpm.append(max(810, 430 + v * [0, 321, 193, 127][gear]))
    freq = interp(gaussian_filter1d(rpm, 4)) / 30 + load * 9 + 0.3 * band(1, 5)
    phase = np.cumsum(freq) * (2 * np.pi / RATE)
    motor = np.zeros(n)
    for multiple, level in [
        (1, 0.48),
        (1.5, 0.10),
        (2, 0.5),
        (3, 0.31),
        (4, 0.20),
        (5, 0.09),
        (7, 0.06),
    ]:
        motor += level * np.sin(phase * multiple + rng.uniform(0, 2 * np.pi))
    road += (0.019 + 0.026 * rolling + 0.042 * load) * (
        motor * (1 + 0.12 * band(8, 27)) + 0.32 * band(80, 290)
    )
    audio = np.stack(
        [road + (0.0035 + 0.006 * rolling) * band(360, 3100) for _ in range(2)], axis=1
    )
    # Pan passing cars by bearing. Use change in distance for the Doppler shift.
    fwd = gaussian_filter1d(np.gradient(vehicle[:, :2], axis=0), 4, axis=0)
    fwd /= np.maximum(1e-4, np.linalg.norm(fwd, axis=1))[:, None]
    for i in range(1, cars.shape[1]):
        rel = cars[:, i, :2] - vehicle[:, :2]
        dist = np.linalg.norm(rel, axis=1)
        pan = (rel[:, 0] * fwd[:, 1] - rel[:, 1] * fwd[:, 0]) / np.maximum(1, dist)
        sel = np.flatnonzero(dist < 55)
        if len(sel) < 2:
            continue
        start, end = t[sel[0]], t[sel[-1]]
        region = (grid >= start) & (grid <= end)
        x = grid[region]
        d = np.interp(x, t, dist)
        side = np.interp(x, t, pan) * 0.68
        v = np.interp(x, t, cars[:, i, 3])
        gain = (
            (4 / np.sqrt(9 + d * d))
            * np.clip((55 - d) / 24, 0, 1)
            * np.clip(v / 9, 0, 1)
        )
        tone = (89 + 9 * i) * (x - d / 343) * 2 * np.pi
        source = 0.055 * band(75, 330, len(x)) + 0.048 * band(500, 1500, len(x))
        source += (
            0.017 * band(1500, 3600, len(x))
            + 0.04 * np.sin(tone)
            + 0.012 * np.sin(2 * tone)
        )
        audio[region] += (gain * source)[:, None] * np.sqrt(
            np.column_stack([1 - side, 1 + side])
        )
    audio *= np.clip(np.minimum(grid / 0.5, (grid[-1] - grid) / 1.2), 0, 1)[:, None]
    audio *= min(0.75 / np.abs(audio).max(), 0.077 / np.sqrt(np.mean(audio**2)))
    print(
        f"Stereo mix {len(audio)} samples, peak {np.abs(audio).max():.3f}, RMS {np.sqrt(np.mean(audio**2)):.3f}"
    )
    wavfile.write(str(wav), RATE, np.rint(audio * 32767).astype(np.int16))


def encode(folder, output, ambient):
    if output.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("Export outside the skill folder.")
    rows = json.loads((folder / "track.json").read_text())
    t = np.asarray([row[0] for row in rows])
    cars = np.asarray([row[1:] for row in rows])
    if (
        len(t) < 3
        or cars.ndim != 3
        or cars.shape[2] != 5
        or not np.isfinite(cars).all()
    ):
        raise ValueError("Invalid telemetry")
    fps = round(1 / np.median(np.diff(t)))
    if not np.allclose(np.diff(t), 1 / fps, atol=0.00051):
        raise ValueError("Inconsistent simulation time")
    if len(list(folder.glob("f*.jpg"))) != len(t) or any(
        not (folder / f"f{i:05d}.jpg").is_file() for i in range(1, len(t) + 1)
    ):
        raise ValueError("A continuous take is required. Use -Record for all frames.")
    delta = np.linalg.norm(np.diff(cars[:, 0, :3], axis=0), axis=1)
    residual = delta - (cars[1:, 0, 3] + cars[:-1, 0, 3]) / (2 * fps)
    print(
        "Travel (m)",
        round(delta.sum(), 1),
        "peak damage by vehicle",
        cars[:, :, 4].max(0),
    )
    if (
        abs(residual).max() > 0.05
        or delta.sum() < 5
        or cars[-1, 0, 3] > 0.75
        or np.any(cars[:, 0, 4] != 0)
    ):
        raise ValueError(
            "Review motion, damage and stopping before accepting this drive"
        )
    ff = ["ffmpeg", "-nostdin", "-loglevel", "error", "-xerror"]
    with tempfile.TemporaryDirectory() as temp:
        args = [
            "-n",
            "-framerate",
            str(fps),
            "-start_number",
            "1",
            "-i",
            str(folder / "f%05d.jpg"),
        ]
        if ambient:
            wav = Path(temp) / "audio.wav"
            sound(fps, t, cars, wav)
            args += [
                "-i",
                str(wav),
                "-c:a",
                "aac",
                "-b:a",
                "160k",
                "-metadata:s:a:0",
                "title=Synthesized road ambience",
            ]
        args += [
            "-c:v",
            "libx264",
            "-threads",
            "4",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "19",
            "-movflags",
            "+faststart",
            str(output),
        ]
        subprocess.run(ff + args, check=True)
    result = subprocess.run(
        ff + ["-i", str(output), "-progress", "pipe:1", "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=True,
    )
    frames = [
        int(line.split("=")[1])
        for line in result.stdout.splitlines()
        if line.startswith("frame=")
    ]
    if not frames or frames[-1] != len(t):
        raise ValueError("Decode frame count mismatch")
    print("Decoded", len(t), "frames at", fps, "fps")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("folder", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--ambient", action="store_true")
    args = cli.parse_args()
    encode(args.folder, args.output, args.ambient)

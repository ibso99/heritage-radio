import argparse
import base64
import hashlib
import json
import math
import os
from array import array
from datetime import datetime, timezone
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import wave

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
MODEL = "gemini-3.8-flash-tts"
VOICE = "Charon"
API = "https://generativelanguage.googleapis.com/v1beta/interactions"


def load_storyboard():
    board = json.loads((ROOT / "storyboard.json").read_text())
    schema = json.loads((ROOT / "schema/storyboard.schema.json").read_text())
    Draft202012Validator(schema).validate(board)
    shots = board["shots"]
    if sum(shot["duration_seconds"] for shot in shots) != board["duration_seconds"]:
        raise ValueError("Shot durations must sum to the storyboard duration.")
    if len({shot["id"] for shot in shots}) != len(shots):
        raise ValueError("Every shot ID must be unique.")
    return board


def audio_response(body, key, shot_id, out):
    for attempt in range(1, 4):
        started = time.monotonic()
        status, usage = "failed", None
        try:
            request = Request(API, data=body, headers={
                "Content-Type": "application/json", "x-goog-api-key": key,
            })
            with urlopen(request, timeout=90) as response:
                result = json.load(response)
            usage = result.get("usage")
            parts = [part for step in result.get("steps", []) for part in step.get("content", [])
                     if part.get("type") == "audio" and part.get("data")]
            if not parts:
                raise ValueError("Gemini returned no audio.")
            data = base64.b64decode(parts[-1]["data"], validate=True)
            if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
                raise ValueError("Gemini did not return the requested WAV format.")
            status = "ok"
            return data
        except HTTPError as error:
            status = f"http_{error.code}"
            if attempt == 3 or (error.code != 429 and error.code < 500):
                raise RuntimeError(f"Gemini TTS returned HTTP {error.code} for {shot_id}.") from None
        except (URLError, TimeoutError):
            status = "connection_error"
            if attempt == 3:
                raise RuntimeError(f"Could not reach Gemini TTS for {shot_id}.") from None
        finally:
            row = {
                "utc": datetime.now(timezone.utc).isoformat(), "stage": "narration",
                "model": MODEL, "voice": VOICE, "shot": shot_id, "attempt": attempt,
                "seed": None, "status": status, "request_sha256": hashlib.sha256(body).hexdigest(),
                "latency_seconds": round(time.monotonic() - started, 3),
                "cost_usd": None, "usage": usage,
            }
            with (out / "runs.jsonl").open("a", encoding="utf-8") as log:
                log.write(json.dumps(row) + "\n")
        time.sleep(2 ** (attempt - 1))


def speech(shot, out, takes):
    if takes is not None:
        path = takes / f"{shot['id']}.wav"
        if not path.is_file():
            raise FileNotFoundError(f"Missing recorded take: {path}")
        return path
    body = json.dumps({
        "model": MODEL,
        "input": [{"type": "user_input", "content": [{
            "type": "text", "text": shot["narration"], "annotations": [{
                "type": "speech_metadata",
                "style": "Conversational Afaan Oromo. Warm, calm storytelling to family.",
            }],
        }]}],
        "response_format": {"type": "audio"},
        "generation_config": {"speech_config": [{"voice": VOICE}]},
    }, ensure_ascii=False).encode()
    cache = out / "narration"
    cache.mkdir(exist_ok=True)
    path = cache / f"{shot['id']}-{hashlib.sha256(body).hexdigest()[:20]}.wav"
    if path.exists():
        print(f"{shot['id']}: cached")
        return path
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise SystemExit("Set GEMINI_API_KEY locally, or supply per-shot WAV recordings via --takes.")
    print(f"{shot['id']}: generating narration")
    data = audio_response(body, key, shot["id"], out)
    with tempfile.NamedTemporaryFile(dir=cache, delete=False) as staged:
        staged.write(data)
    Path(staged.name).replace(path)
    return path


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *map(str, args)], check=True)


def write_radio_score(path, duration):
    """Make an original plucked-note pattern for the first audience cut."""
    rate = 24000
    beat_seconds = 60 / 84
    # An original pattern in the middle register so it carries on phone speakers.
    melody = (60, 64, 67, 64, 57, 60, 64, 60, 53, 57, 60, 57, 55, 59, 62, 59)
    bass = (48, 45, 41, 43)
    samples = array("h")
    for index in range(duration * rate):
        position = index / rate
        beat = int(position / beat_seconds)
        note_time = position - beat * beat_seconds
        note = melody[beat % len(melody)]
        frequency = 440 * 2 ** ((note - 69) / 12)
        phase = 2 * math.pi * frequency * note_time
        pluck = min(1, note_time / 0.015) * math.exp(-4.3 * note_time)
        bar_time = position % (4 * beat_seconds)
        low_note = bass[(beat // 4) % len(bass)]
        low_frequency = 440 * 2 ** ((low_note - 69) / 12)
        low = math.sin(2 * math.pi * low_frequency * bar_time)
        low *= min(1, bar_time / 0.025) * math.exp(-1.6 * bar_time)
        fade = min(1, position / 0.8, (duration - position) / 2.5)
        signal = (0.20 * pluck * (math.sin(phase) + 0.25 * math.sin(2 * phase)) + 0.06 * low) * fade
        samples.append(round(signal * 32767))
    if os.sys.byteorder != "little":
        samples.byteswap()
    with wave.open(str(path), "wb") as score:
        score.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        score.writeframes(samples.tobytes())


def cut(board, out, takes):
    with tempfile.TemporaryDirectory() as directory:
        scratch = Path(directory)
        segments = []
        for shot in board["shots"]:
            slot = shot["duration_seconds"]
            segment = scratch / f"{shot['id']}.wav"
            if shot["narration"]:
                path = speech(shot, out, takes)
                with wave.open(str(path), "rb") as audio:
                    duration = audio.getnframes() / audio.getframerate()
                if duration > slot:
                    raise SystemExit(f"{shot['id']}: take is {duration:.1f}s for a {slot}s slot. Rebalance the storyboard before rerunning.")
                ffmpeg("-i", path, "-af", "apad", "-t", slot, "-ar", 24000, "-ac", 1, "-c:a", "pcm_s16le", segment)
            else:
                ffmpeg("-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", slot, "-c:a", "pcm_s16le", segment)
            segments.append(segment)
        manifest = scratch / "segments.txt"
        manifest.write_text("".join(f"file '{path.name}'\n" for path in segments))
        duration = board["duration_seconds"]
        music = out / "radio-score.wav"
        write_radio_score(music, duration)
        mix = (
            "[0:a]asplit=2[voice][side];"
            "[1:a][side]sidechaincompress=threshold=0.018:ratio=7:attack=15:release=350[ducked];"
            "[voice][ducked]amix=duration=first:normalize=0,alimiter=limit=0.95:level=0[a]"
        )
        ffmpeg("-f", "concat", "-safe", 0, "-i", manifest, "-i", music,
               "-f", "lavfi", "-i", "color=c=black:s=960x540:r=24",
               "-filter_complex", mix,
               "-map", "2:v", "-map", "[a]", "-t", duration, "-c:v", "libx264",
               "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags", "+faststart", out / "radio-cut.mp4")


def main():
    parser = argparse.ArgumentParser(description="Make the black-screen Heritage Short radio cut.")
    parser.add_argument("--takes", type=Path, help="Directory with optional human WAVs named by shot ID.")
    parser.add_argument("--output", type=Path, default=ROOT / "outputs")
    parser.add_argument("--validate", action="store_true")
    args = parser.parse_args()
    board = load_storyboard()
    if args.validate:
        print(f"{len(board['shots'])} shots, {board['duration_seconds']} seconds. Storyboard validated.")
        return
    if shutil.which("ffmpeg") is None:
        raise SystemExit("Install FFmpeg before rendering.")
    args.output.mkdir(parents=True, exist_ok=True)
    cut(board, args.output, args.takes)
    print(args.output / "radio-cut.mp4")


if __name__ == "__main__":
    main()

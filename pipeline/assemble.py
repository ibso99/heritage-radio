"""Assemble a subtitled Heritage Short from approved stills and the radio cut."""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFont

from radio_cut import ROOT, load_storyboard

FORMATS = {"horizontal": (1280, 720), "vertical": (720, 1280)}
FONT_PATHS = (
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/Library/Fonts/Arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
)


def render_ffmpeg(*args):
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *map(str, args)],
        check=True,
    )


def wrap_text(text, font, max_width):
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if line and font.getlength(trial) > max_width:
            lines.append(line)
            line = word
        else:
            line = trial
    if line:
        lines.append(line)
    return "\n".join(lines)


def draw_text_plate(path, text, width, height, font_path, end_card=False):
    fill = (0, 0, 0, 255) if end_card else (0, 0, 0, 0)
    plate = Image.new("RGBA", (width, height), fill)
    draw = ImageDraw.Draw(plate)
    size = 56 if end_card else (40 if width > height else 36)
    font = ImageFont.truetype(str(font_path), size)
    lines = wrap_text(text, font, int(width * 0.82))
    if lines:
        spacing = 8
        left, top, right, bottom = draw.multiline_textbbox(
            (0, 0), lines, font=font, spacing=spacing, align="center",
        )
        content_width, content_height = right - left, bottom - top
        x = (width - content_width) // 2
        y = (height - content_height) // 2 if end_card else int(height * 0.87) - content_height
        if not end_card:
            draw.rounded_rectangle(
                (x - 16, y - 12, x + content_width + 16, y + content_height + 12),
                radius=12, fill=(0, 0, 0, 200),
            )
        draw.multiline_text(
            (x - left, y - top), lines, font=font, spacing=spacing,
            fill=(255, 255, 255, 255), align="center",
        )
    plate.save(path)


def make_segment(shot, frame, destination, dimensions, font_path, end_card, motion=None):
    width, height = dimensions
    duration = shot["duration_seconds"]
    plate = destination.with_suffix(".png")
    draw_text_plate(
        plate, end_card if end_card is not None else shot["subtitle_en"],
        width, height, font_path, end_card=end_card is not None,
    )
    encode = (
        "-an", "-t", duration, "-r", 24, "-c:v", "libx264", "-preset", "fast",
        "-crf", 19, "-pix_fmt", "yuv420p", "-threads", 2, destination,
    )
    if end_card is not None:
        render_ffmpeg("-loop", 1, "-framerate", 24, "-i", plate, *encode)
        return
    if motion is not None:
        # Slow a short motion take up to 2x, then hold its last frame if needed.
        raw_duration = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(motion)],
            text=True,
        )
        clip_duration = float(raw_duration.strip())
        if clip_duration <= 0:
            raise ValueError(f"Motion clip must have positive duration: {motion}")
        speed = max(1, min(2, duration / clip_duration))
        filters = (
            f"[0:v]setpts={speed:.8f}*PTS,fps=24,"
            f"scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},setsar=1,tpad=stop_mode=clone:stop_duration={duration}[clip];"
            "[clip][1:v]overlay[v]"
        )
        render_ffmpeg(
            "-i", motion, "-loop", 1, "-framerate", 24, "-i", plate,
            "-filter_complex_threads", 1, "-filter_complex", filters,
            "-map", "[v]", *encode,
        )
        return
    # Scale above the output resolution before zooming to reduce pixel jitter.
    # Keep crop and motion centered, as specified in the keyframe prompts.
    image = (
        f"scale={width * 2}:{height * 2}:force_original_aspect_ratio=increase,"
        f"crop={width * 2}:{height * 2},setsar=1,"
    )
    frames = duration * 24
    zoom = f"1.06-0.06*on/{frames - 1}" if shot["id"] == "s08" else f"1+0.06*on/{frames - 1}"
    image += (
        f"zoompan=z='{zoom}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':"
        f"d={frames}:s={width}x{height}:fps=24"
    )
    render_ffmpeg(
        "-i", frame, "-loop", 1, "-framerate", 24, "-i", plate,
        "-filter_complex_threads", 1,
        "-filter_complex", f"[0:v]{image}[still];[still][1:v]overlay[v]",
        "-map", "[v]", *encode,
    )


def assemble(board, source, size, label, font_path, motion_dir=None):
    prefix = "motion-cut" if motion_dir else "rough-cut"
    destination = source / f"{prefix}-{label}.mp4"
    with tempfile.TemporaryDirectory(dir=source) as directory:
        scratch = Path(directory)
        parts = []
        for index, shot in enumerate(board["shots"]):
            shot_id = shot["id"]
            end_card = board["end_card"] if index == len(board["shots"]) - 1 else None
            frame = source / "keyframes" / f"{shot_id}.png"
            part = scratch / f"{shot_id}.mp4"
            clip = motion_dir / f"{shot_id}.mp4" if motion_dir and end_card is None else None
            motion = clip if clip and clip.is_file() else None
            print(f"{label}: {shot_id}" + (" (motion clip)" if motion else ""), flush=True)
            make_segment(shot, frame, part, size, font_path, end_card, motion)
            parts.append(part)
        manifest = scratch / "segments.txt"
        manifest.write_text("".join(f"file '{p.name}'\n" for p in parts), encoding="utf-8")
        staged = scratch / "rough-cut.mp4"
        render_ffmpeg(
            "-f", "concat", "-safe", 0, "-i", manifest, "-i", source / "radio-cut.mp4",
            "-map", "0:v:0", "-map", "1:a:0", "-c", "copy", "-movflags", "+faststart",
            "-t", board["duration_seconds"], staged,
        )
        staged.replace(destination)
    print(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", choices=(*FORMATS, "both"), default="both")
    parser.add_argument("--outputs", type=Path, default=ROOT / "outputs")
    parser.add_argument("--font", type=Path, help="Override the subtitle font with a local TTF file.")
    parser.add_argument("--motion-dir", type=Path, help="Use matching shot ID MP4s from this directory.")
    args = parser.parse_args()
    board = load_storyboard()
    if shutil.which("ffmpeg") is None:
        raise SystemExit("Install FFmpeg before assembling the cut.")
    if args.motion_dir and shutil.which("ffprobe") is None:
        raise SystemExit("Install FFprobe before using motion clips.")
    if args.motion_dir and not any(
        (args.motion_dir / f"{shot['id']}.mp4").is_file() for shot in board["shots"][:-1]
    ):
        raise SystemExit("The motion directory has no MP4s named after a storyboard shot.")
    source = args.outputs.resolve()
    needed = [source / "radio-cut.mp4"]
    needed.extend(source / "keyframes" / f"{shot['id']}.png" for shot in board["shots"][:-1])
    missing = [str(path) for path in needed if not path.is_file()]
    if missing:
        raise SystemExit("Missing input files:\n" + "\n".join(missing))
    font = args.font or next((Path(path) for path in FONT_PATHS if Path(path).is_file()), None)
    if font is None or not font.is_file():
        raise SystemExit("No subtitle font found. Pass a TTF file with --font.")
    for label in (FORMATS if args.format == "both" else [args.format]):
        assemble(board, source, FORMATS[label], label, font, args.motion_dir)


if __name__ == "__main__":
    main()

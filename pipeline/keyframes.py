"""Generate and cache storyboard stills with Cloudflare Workers AI."""
import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4

from radio_cut import ROOT, load_storyboard

MODEL = "@cf/black-forest-labs/flux-2-klein-4b"
OUT = ROOT / "outputs"


def normalize_image(data, destination, reference=False):
    command = ["ffmpeg", "-v", "error", "-y", "-i", "pipe:0", "-frames:v", "1"]
    if reference:
        command += ["-vf", "scale=480:480:force_original_aspect_ratio=decrease"]
    command += ["-c:v", "png", "-f", "image2", str(destination)]
    subprocess.run(command, input=data, check=True)


def multipart(fields, references):
    boundary = uuid4().hex
    chunks = []
    for name, value in fields.items():
        header = f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n'
        chunks.append((header + str(value) + "\r\n").encode())
    for index, image in enumerate(references):
        header = (
            f'--{boundary}\r\nContent-Disposition: form-data; name="input_image_{index}"; '
            f'filename="reference-{index}.png"\r\nContent-Type: image/png\r\n\r\n'
        )
        chunks.extend([header.encode(), image, b"\r\n"])
    chunks.append(f"--{boundary}--\r\n".encode())
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


def request_image(fields, references, shot, digest):
    account = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "")
    token = os.environ.get("CLOUDFLARE_API_TOKEN")
    if not re.fullmatch(r"[0-9a-fA-F]{32}", account) or not token:
        raise SystemExit("Set CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN in your local environment.")
    body, content_type = multipart(fields, references)
    endpoint = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{MODEL}"
    request = Request(endpoint, data=body, headers={
        "Authorization": f"Bearer {token}", "Content-Type": content_type,
    })
    for attempt in range(1, 4):
        started = time.monotonic()
        status = "failed"
        try:
            with urlopen(request, timeout=120) as response:
                payload = json.load(response)
            result = payload.get("result")
            if not payload.get("success") or not isinstance(result, dict) or not result.get("image"):
                raise RuntimeError("Workers AI returned no image. Check model access in the Cloudflare dashboard.")
            image = base64.b64decode(result["image"], validate=True)
            status = "ok"
            return image
        except HTTPError as error:
            status = f"http_{error.code}"
            if attempt == 3 or (error.code != 429 and error.code < 500):
                raise RuntimeError(f"Workers AI returned HTTP {error.code} for {shot}.") from None
        except (URLError, TimeoutError):
            status = "connection_error"
            if attempt == 3:
                raise RuntimeError(f"Could not reach Workers AI for {shot}.") from None
        finally:
            record = {
                "utc": datetime.now(timezone.utc).isoformat(), "stage": "keyframes",
                "model": MODEL, "shot": shot, "attempt": attempt, "status": status,
                "seed": fields["seed"], "parameters": fields, "request_sha256": digest,
                "reference_count": len(references), "cost_usd": None,
                "latency_seconds": round(time.monotonic() - started, 3),
            }
            with (OUT / "runs.jsonl").open("a", encoding="utf-8") as log:
                log.write(json.dumps(record, ensure_ascii=False) + "\n")
        time.sleep(2 ** (attempt - 1))


def generate(shot, style, references, guidance, seed):
    shot_id = shot["id"]
    prompt = (
        f"{shot['image_prompt']} {style} "
        "Make one landscape still with no lettering, logo, or border. "
        "Keep the main basket, hands, or action in the central third for a vertical crop. "
        "A ta'ee is a woven bamboo basket."
    )
    if guidance:
        prompt += " " + " ".join(guidance)
    fields = {"prompt": prompt, "width": 1024, "height": 576, "seed": seed}
    inputs = {"model": MODEL, "fields": fields, "references": [
        hashlib.sha256(data).hexdigest() for data in references
    ]}
    digest = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
    keyframes = OUT / "keyframes"
    cache = keyframes / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    cached = cache / f"{shot_id}-{digest[:24]}.png"
    output = keyframes / f"{shot_id}.png"
    with tempfile.TemporaryDirectory(dir=keyframes) as directory:
        temp = Path(directory) / "keyframe.png"
        if not cached.exists():
            print(f"{shot_id}: generating keyframe", flush=True)
            normalize_image(request_image(fields, references, shot_id, digest), temp)
            temp.replace(cached)
        else:
            print(f"{shot_id}: cached", flush=True)
        shutil.copyfile(cached, temp)
        temp.replace(output)
    print(output)


def prepare_references(basket, style_reference, continuity_reference=None):
    images, guidance = [], []
    with tempfile.TemporaryDirectory() as directory:
        for path, instruction in (
            (basket, "When the scene includes a basket, match its shape and bamboo weave to image {i}."),
            (style_reference, "Use image {i} as a reference for the palette and illustration style."),
            (continuity_reference,
             "Treat image {i} as another shot of the same moment. Keep the same number of walkers, "
             "relative heights, left-to-right order, clothing colors, and reddish forest path. "
             "Show the people from behind. Use the camera distance and action in the shot description, "
             "and include any handheld items described there."),
        ):
            if path is None:
                continue
            image = Path(directory) / "reference.png"
            normalize_image(path.read_bytes(), image, reference=True)
            guidance.append(instruction.format(i=len(images)))
            images.append(image.read_bytes())
    return images, guidance


def main():
    board = load_storyboard()
    # The final storyboard slot is the end card, which is drawn in assembly.
    shots = {shot["id"]: shot for shot in board["shots"][:-1]}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shot", choices=shots, required=False,
                        help="Run one shot. Omit to generate all story stills.")
    parser.add_argument("--basket", type=Path, help="Photo of the family ta'ee.")
    parser.add_argument("--style-reference", type=Path, help="Approved style still.")
    parser.add_argument("--continuity-reference", type=Path,
                        help="Approved walking still with the same group and path.")
    parser.add_argument("--seed", type=int, help="Override the deterministic default seed.")
    args = parser.parse_args()
    references, guidance = prepare_references(args.basket, args.style_reference, args.continuity_reference)
    for shot_id in ([args.shot] if args.shot else shots):
        seed = args.seed if args.seed is not None else 7010 + int(shot_id[1:])
        generate(shots[shot_id], board["style"], references, guidance, seed)


if __name__ == "__main__":
    main()

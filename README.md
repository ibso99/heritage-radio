# The Song on the Way to the Coffee Farm

A 75-second Heritage Short about walking to my family’s coffee farm as a child, carrying food and a bamboo basket called a *ta'ee*. We sang along the way. Years later, I heard the song again and realized what we had been singing about.

The film uses Afaan Oromo narration, burned-in English subtitles, an original instrumental score, and a “Made with AI” end card. It exports in 16:9 and 9:16.

## Setup

Install Python 3.10 or newer and FFmpeg with H.264 encoding. From the project root, create an environment and install the dependencies.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt Pillow
python pipeline/radio_cut.py --validate
```

## Build from the storyboard

Add your own credentials to a local `.env`.

```dotenv
GEMINI_API_KEY='your_key'
CLOUDFLARE_ACCOUNT_ID='your_account_id'
CLOUDFLARE_API_TOKEN='your_workers_ai_token'
```

Place the basket reference at `references/taee.jpg`, or pass its path with `--basket`. Load the environment and build both formats with one command.

```sh
set -a
source ./.env
set +a
python pipeline/build_film.py
```

The build validates `storyboard.json`, creates or reuses narration with Gemini 3.8 Flash TTS, mixes the instrumental under the voice, and creates or reuses keyframes with FLUX.2 klein 4B on Cloudflare Workers AI. S04 runs before S02 so the wide shot can guide continuity in the closer walking shot. FFmpeg assembles the stills with slow camera moves, subtitles, and the end card.

The generated files are `outputs/rough-cut-horizontal.mp4` and `outputs/rough-cut-vertical.mp4`. A new generation can replace an existing still and rebuild those files. Keep copies of approved exports before regenerating assets.

## Rebuild with approved assets

With the eight approved `s01.png` through `s08.png` stills in `outputs/keyframes/` and the approved mix at `outputs/radio-cut.mp4`, run:

```sh
python pipeline/build_film.py --approved
```

This route needs no API credentials. Use it to assemble the chosen artwork and audio again. The stills and radio cut must be available locally because generated outputs are ignored by default. Both build modes accept `--format vertical` or `--format horizontal` to export just one version.

## Reproducibility and evidence

- `storyboard.json` contains the shot list, durations, prompts, narration, and subtitles. `schema/storyboard.schema.json` validates the inputs.
- `outputs/runs.jsonl` records model calls and elapsed time. Request hashes key the caches. A cache hit is shown in the terminal and does not create a new model-call record.
- I ran both build commands on my Mac and got both exports. The generation run reused all six narration takes, generated S01, and reused the remaining seven keyframes. This verified the pipeline with an existing cache. An empty-cache run from a clean clone remains unverified.
- `DESIGN.md` records audience feedback and the edits it prompted. `FAILURES.md` documents the quiet score, repeated basket imagery, and the unavailable Colab GPU. The submitted cut uses FFmpeg motion on the stills.
- The YouTube recording is a memory reference. The film’s soundtrack is an original instrumental generated in code. Local credentials and the virtual environment stay out of the repository.

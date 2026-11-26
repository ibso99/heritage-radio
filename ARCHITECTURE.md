# Architecture

`storyboard.json` is the interface between stages. It contains nine shot IDs, shot lengths, visual prompts, narration, English subtitles, and the disclosure card. `schema/storyboard.schema.json` validates structure. The loader also checks shot ID uniqueness and that durations add up to 75 seconds.

| Stage | Inputs | Outputs |
|---|---|---|
| Narration and radio cut | Storyboard narration and timing, Gemini TTS or approved WAV takes | Cached WAVs, original instrumental WAV, and a 75-second radio-cut MP4 |
| Keyframes | Shot image prompt, style, seed, optional reference images | Eight PNG stills and a cache keyed by the generation inputs |
| Assembly | Approved stills, audio mix, shot timing, subtitles | Horizontal and vertical H.264/AAC MP4s with burned-in subtitles and the AI end card |

`pipeline/build_film.py` runs the stages in order. S04 supplies the continuity reference for S02. The basket photo supplies the object reference for S01 and S07. `--approved` assembles the selected stills and radio cut directly without provider calls. The still-based submission uses FFmpeg to add camera movement. The optional Wan experiment and motion-clip assembly are described in `FAILURES.md`.

Narration caches depend on the complete generation request. Keyframe caches depend on the model, prompt, dimensions, seed, and hashes of the reference images. Changing a duration or subtitle alone does not require another model call unless a generation input changes. Both generation stages log attempted calls to `outputs/runs.jsonl`. A rerun can reuse successful earlier outputs after a provider error. Assembling the film is a local operation and does not require API credentials.

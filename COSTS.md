# Cost and runtime evidence

The workflow uses Gemini for narration and Cloudflare Workers AI for stills. FFmpeg assembly and score synthesis run locally. The Wan test did not reach generation. No measured Wan inference time or charge is available.

`outputs/runs.jsonl` is the source for recorded model-call latency. The scripts leave monetary cost blank. An actual provider charge and list-price equivalent have not been verified. Cache reuse avoids those calls entirely. In the observed one-command run on my Mac, six narration takes and seven stills were cached, and one new still was generated. In the separate narration edit test, five takes were cached and S05 was regenerated.

To summarize successful model calls from the local log, run this from the project root:

```sh
python - <<'PY'
from collections import defaultdict
import json
from pathlib import Path

data = defaultdict(list)
for line in Path("outputs/runs.jsonl").read_text().splitlines():
    row = json.loads(line)
    if row.get("status") == "ok":
        data[row["stage"]].append(float(row["latency_seconds"]))
for stage, times in sorted(data.items()):
    print(f"{stage}: {len(times)} calls, {sum(times):.1f}s total, {sum(times)/len(times):.1f}s mean")
PY
```

The latency summary describes elapsed request time, which can include network wait. It does not estimate GPU time or billing.

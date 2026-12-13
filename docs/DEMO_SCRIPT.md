# Before you ship, rehearse the way back

The primary 2:49 demonstration adds AI-generated English narration and synchronized captions to the original picture. The caption-only edition remains available. [Narrated demonstration](https://youtu.be/-sRhJjBfKG8) · [Caption-only demonstration](https://youtu.be/Lz0pHefKGjU)

The original cut is a caption-led 2:49 MP4. It uses original motion diagrams, recorded observations, the actual workstation and outputs from two real independent checker invocations. Motion diagrams are labeled. The native experiments occurred during acquisition, separately from rendering.

| Time | What to inspect |
|---|---|
| 0:00–0:15 | CONTINUUM introduces recovery testing for embedded release engineers. The configuration writer changes the threshold format and exits. |
| 0:15–0:40 | QNX clients observe the same error after two different writer histories. The blind retry example begins at 0:27, within the first 30 seconds. |
| 0:40–1:05 | The workstation shows why retry and skip each lose a case. |
| 1:05–1:35 | Inspection and receipt replay each reach one effect in the recorded cases. |
| 1:35–1:55 | The checker accepts a certificate and rejects a copy with a required branch removed. |
| 1:55–2:25 | Industrial rollback, protected restore and the Release Passport. |
| 2:25–2:49 | Three separately collected QNX acquisitions reproduced the same eight outcomes, totaling 24 trials. The film closes with limitations and the reproducible CLI. |

The frame schedule and exact caption text live in [story.json](../demo/film/story.json). Install the frontend dependencies, Playwright's Chromium, FFmpeg with libx264 and PT Sans/PT Mono on the rendering host. Run from the source root using two fresh output paths.

```sh
npm --prefix frontend run build
python3 scripts/export_explorer.py --out build/film-site
node demo/film/render.mjs build/film-site build/film-output
ffprobe -v error -show_streams -show_format build/film-output/continuum.mp4
```

The output has a 1600 × 900 H.264 video stream, English switchable subtitles and captions in the frames. This renderer produces the silent caption-only edition. The film has no music, synthetic voice or external stock footage. The renderer also writes the cover, two screenshots and WebVTT captions. [Production assets](../demo/film) · [Media notices](../THIRD_PARTY_NOTICES.md)

The exact hashes and stream metadata for the reviewed cut are in [the edition receipt](../demo/film/edition.json). Rendering again can produce different encodings on another host. The public packager compares the selected cut against this receipt before copying it.

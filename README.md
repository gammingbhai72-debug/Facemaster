# FaceMeter — source project

FaceMeter is a mobile-friendly web app prototype with a FastAPI backend for image-specific facial-structure analysis and styling suggestions.

## Included
- `index.html` — responsive dark UI, animated blue/violet liquid-style background, camera/gallery/drag-drop upload, preview/remove, 18+ self-attestation, and results view.
- `backend/main.py` — FastAPI app, health endpoint, image validation/conversion, OpenAI vision request, category score validation, and same-origin homepage serving.
- `backend/requirements.txt` — Python dependencies.
- `render.yaml` — Render Blueprint deployment settings.
- `.gitignore` — excludes secrets and Python build files.

## Image formats
JPEG/JPG, PNG, WEBP, HEIC/HEIF, AVIF, GIF (first frame), BMP, TIFF/TIF and ICO are enabled through Pillow decoders. SVG and camera RAW formats are deliberately not accepted. Actual decoding is performed on the server; extensions alone are not trusted.

Limits: 15 MB upload, 6000 × 6000 maximum dimensions. All accepted images are converted to RGB JPEG in memory before the vision request.

## Run locally
Requires Python 3.10+.

```bash
cd backend
python -m venv .venv
# Activate the environment:
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Set environment variables in your shell (never put your key in the HTML or Git):
```bash
# macOS/Linux
export OPENAI_API_KEY="YOUR_KEY"
export OPENAI_MODEL="gpt-4.1-mini"

# Windows PowerShell
$env:OPENAI_API_KEY="YOUR_KEY"
$env:OPENAI_MODEL="gpt-4.1-mini"
```

Run from the project root:
```bash
uvicorn backend.main:app --reload
```
Open `http://127.0.0.1:8000`. Health check: `http://127.0.0.1:8000/health`.

## Deploy to Render from GitHub
1. Create a private GitHub repository and upload all files/folders from this project ZIP to its root.
2. In Render, select **New → Blueprint**, connect the repository, and let Render read `render.yaml`.
3. Add `OPENAI_API_KEY` as a secret environment variable in Render. Do not commit or share the key.
4. Deploy. The FastAPI service serves both the HTML page and `/api/analyze` from one origin.

The included Render free tier is suitable for initial testing only; free services can sleep when idle. Check current Render pricing/limits before relying on it.

## Important limitations — not production-ready yet
- This is source code, not a deployed/live website. A valid server deployment and API key are required for analysis.
- The 18+ checkbox is self-attestation, not reliable age verification. It cannot guarantee minors will not lie about their age.
- A model's visual estimate of age is unreliable; do not treat it as identity or age verification.
- The analysis is subjective and not a scientific facial measurement. Scores should not be presented as objective truth.
- The API request uses `store=False`, but that alone is not a blanket promise of zero provider retention. Review the OpenAI API data controls, applicable retention terms and privacy obligations before launch.
- The original image is not written to disk by this app. It is sent to the configured AI provider for analysis; provider-side handling is governed by that provider's terms.
- Add rate limiting, request timeouts, monitoring, abuse protection, secure headers, a reviewed privacy notice, and production security review before public release.
- Run format tests on real HEIC/HEIF/AVIF samples from target phones before claiming universal compatibility.

## Tests
From the `backend` folder:
```bash
pip install pytest
pytest -q
```

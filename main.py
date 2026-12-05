import base64
import io
import json
import os
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from openai import OpenAI
from PIL import Image, UnidentifiedImageError
from pillow_heif import register_heif_opener
import pillow_avif  # registers AVIF support with Pillow

register_heif_opener()

MAX_BYTES = 15 * 1024 * 1024
MAX_SIDE = 6000
ALLOWED_FORMATS = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp", "GIF": "image/gif", "HEIF": "image/heif", "HEIC": "image/heic", "AVIF": "image/avif", "BMP": "image/bmp", "TIFF": "image/tiff", "ICO": "image/x-icon"}

app = FastAPI(title="FaceMeter API", version="0.1.0")
FRONTEND_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "index.html"))

# Restrict this list to your deployed frontend origin before production.
allowed_origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in allowed_origins if origin.strip()],
    allow_credentials=False,
    allow_methods=["POST", "GET"],
    allow_headers=["Content-Type"],
)

CATEGORIES = [
    "facial_symmetry",
    "facial_proportions",
    "jawline_structure",
    "chin_structure",
    "cheekbone_structure",
    "eye_area",
    "nose_proportions",
    "forehead_structure",
    "midface_proportions",
]

ANALYSIS_INSTRUCTIONS = """
You are the visual analysis engine for FaceMeter. Analyze ONLY visible facial structure/anatomy.
Do not score photo quality, lighting, camera angle, expression, grooming, makeup, clothing, or background.
Do not infer personality, health, ethnicity, identity, or protected traits.
The user has confirmed they are 18 or older. If the image does not clearly show one adult face, return
{"error":"Please upload a clear photo showing one adult face."} and do not score.
Scores are subjective visual estimates, not scientific measurements or objective attractiveness facts.
Assess each category separately on a 0-10 scale using only visible evidence. If a category cannot be
judged, set score to null and explain why; never invent evidence. Do not force scores to differ if
features genuinely look similar, but assess the actual image rather than using a fixed template.
For each category return: score (number 0-10 or null), observation (specific and concise), confidence
("low", "medium", or "high"). Give practical style recommendations tied to visible structure:
hairstyles, beard styles, eyeglasses/sunglasses, clothing/collars, necklines, accessories,
outfit combinations, and color recommendations. Explain why each suggestion may work.
Return ONLY valid JSON with this shape:
{
 "categories": {
   "facial_symmetry":{"score":0,"observation":"","confidence":"medium"},
   "facial_proportions":{"score":0,"observation":"","confidence":"medium"},
   "jawline_structure":{"score":0,"observation":"","confidence":"medium"},
   "chin_structure":{"score":0,"observation":"","confidence":"medium"},
   "cheekbone_structure":{"score":0,"observation":"","confidence":"medium"},
   "eye_area":{"score":0,"observation":"","confidence":"medium"},
   "nose_proportions":{"score":0,"observation":"","confidence":"medium"},
   "forehead_structure":{"score":0,"observation":"","confidence":"medium"},
   "midface_proportions":{"score":0,"observation":"","confidence":"medium"}
 },
 "styling":{"hairstyles":[],"beard_styles":[],"eyewear":[],"clothing_and_collars":[],"necklines":[],"accessories":[],"outfit_combinations":[],"colors":[]},
 "limitations":"A short reminder that this is a subjective visual estimate."
}
Each styling list item should be an object with "suggestion" and "reason". Keep the language respectful and non-judgmental.
"""

def load_and_validate(raw: bytes) -> tuple[Image.Image, str]:
    if not raw:
        raise HTTPException(400, "The uploaded file is empty.")
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, "Image exceeds the 15 MB limit.")
    try:
        image = Image.open(io.BytesIO(raw))
        image_format = (image.format or "").upper()
        if image_format not in ALLOWED_FORMATS:
            raise HTTPException(415, "Supported formats for this first backend build: JPG, PNG, WEBP and GIF.")
        image.verify()
        image = Image.open(io.BytesIO(raw))
        if image.width > MAX_SIDE or image.height > MAX_SIDE:
            raise HTTPException(413, "Image dimensions must not exceed 6000 × 6000 pixels.")
        if image_format == "GIF":
            image.seek(0)  # Analyze only the first frame.
        image = image.convert("RGB")
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", quality=90, optimize=True)
        return image, "image/jpeg"
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, ValueError):
        raise HTTPException(400, "The file could not be decoded as a valid image.")

@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "facemeter-api"}

@app.post("/api/analyze")
async def analyze(
    photo: UploadFile = File(...),
    adult_confirmed: bool = Form(...),
) -> dict[str, Any]:
    if not adult_confirmed:
        raise HTTPException(403, "Full facial structure scoring is available only after 18+ confirmation.")
    raw = await photo.read(MAX_BYTES + 1)
    await photo.close()

    image, mime_type = load_and_validate(raw)
    output = io.BytesIO()
    image.save(output, format="JPEG", quality=90, optimize=True)
    data_url = "data:image/jpeg;base64," + base64.b64encode(output.getvalue()).decode("ascii")

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise HTTPException(503, "AI analysis is not configured yet. Add OPENAI_API_KEY on the server.")
    model = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

    try:
        client = OpenAI(api_key=api_key)
        response = client.responses.create(
            model=model,
            store=False,
            instructions=ANALYSIS_INSTRUCTIONS,
            input=[{
                "role": "user",
                "content": [
                    {"type": "input_text", "text": "Analyze this uploaded face photo and return the required JSON."},
                    {"type": "input_image", "image_url": data_url, "detail": "high"},
                ],
            }],
        )
        payload = json.loads(response.output_text)
    except json.JSONDecodeError:
        raise HTTPException(502, "The analysis service returned an unreadable result. Please try again.")
    except Exception:
        # Do not leak provider credentials, request payloads, or internal exception details.
        raise HTTPException(502, "The AI analysis service could not complete this request.")

    if payload.get("error"):
        raise HTTPException(422, payload["error"])
    categories = payload.get("categories", {})
    valid_scores = []
    for key in CATEGORIES:
        item = categories.get(key)
        if not isinstance(item, dict):
            raise HTTPException(502, "The analysis response was incomplete. Please try again.")
        score = item.get("score")
        if score is not None:
            if not isinstance(score, (int, float)) or not 0 <= score <= 10:
                raise HTTPException(502, "The analysis response contained an invalid score.")
            valid_scores.append(float(score))
    if not valid_scores:
        raise HTTPException(422, "There was not enough visible facial information to score this photo.")

    # Equal-weight mean over assessable categories only; never fabricate missing category scores.
    payload["overall_score"] = round(sum(valid_scores) / len(valid_scores), 1)
    payload["scored_categories"] = len(valid_scores)
    payload["total_categories"] = len(CATEGORIES)
    return payload


@app.get("/", include_in_schema=False)
def homepage():
    if not os.path.isfile(FRONTEND_FILE):
        raise HTTPException(404, "FaceMeter frontend file is missing.")
    return FileResponse(FRONTEND_FILE, media_type="text/html")

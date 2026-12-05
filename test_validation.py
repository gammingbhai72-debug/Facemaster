import io
import pytest
from fastapi import HTTPException
from PIL import Image
from main import load_and_validate

def make_image(fmt="PNG"):
    buffer = io.BytesIO()
    Image.new("RGB", (32, 32), "white").save(buffer, format=fmt)
    return buffer.getvalue()

@pytest.mark.parametrize("fmt", ["PNG", "JPEG", "WEBP", "BMP", "TIFF"])
def test_common_formats_normalize_to_rgb(fmt):
    image, mime = load_and_validate(make_image(fmt))
    assert image.mode == "RGB"
    assert mime == "image/jpeg"

def test_empty_upload_rejected():
    with pytest.raises(HTTPException) as error:
        load_and_validate(b"")
    assert error.value.status_code == 400

def test_non_image_rejected():
    with pytest.raises(HTTPException) as error:
        load_and_validate(b"not an image")
    assert error.value.status_code == 400

def test_too_large_rejected():
    with pytest.raises(HTTPException) as error:
        load_and_validate(b"x" * (15 * 1024 * 1024 + 1))
    assert error.value.status_code == 413

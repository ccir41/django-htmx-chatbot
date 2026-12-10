"""Checks for uploaded files.

Rule number one with uploads: never trust the browser. The `accept` attribute on
<input type="file"> is only a hint; anyone can send any file to our URL. So every
check that matters happens here, in Python, by looking at the file's actual bytes.

Django's convention: validation code raises django.core.exceptions.ValidationError
with a message meant for the user; forms catch it and show it as a field error.
"""
from pathlib import Path

from django.core.exceptions import ValidationError
from PIL import Image

MAX_FILES = 5                    # per message
MAX_BYTES = 5 * 1024 * 1024      # 5 MB per file (Claude's limit for one image)

# File extension -> the content type we expect.
IMAGE_TYPES = {'.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png'}
DOCUMENT_TYPES = {'.pdf': 'application/pdf'}
TEXT_TYPES = {'.txt': 'text/plain', '.md': 'text/markdown', '.markdown': 'text/markdown'}
ALLOWED_TYPES = IMAGE_TYPES | DOCUMENT_TYPES | TEXT_TYPES  # `|` merges two dicts

# For <input type="file" accept="...">, so the file picker only offers these.
ACCEPT = ','.join(ALLOWED_TYPES)

# What Pillow calls each image format -> its content type.
PILLOW_FORMATS = {'JPEG': 'image/jpeg', 'PNG': 'image/png'}


def check_attachment(uploaded) -> str:
    """Check an uploaded file and return its real content type, or raise ValidationError.

    Used by AttachmentForm (forms.py). Like Django's own validators it raises
    ValidationError with a message for the user; unlike them it also returns
    the content type it found, so the form doesn't have to look again.
    """
    extension = Path(uploaded.name).suffix.lower()
    if extension not in ALLOWED_TYPES:
        raise ValidationError('This file type is not supported. Use JPG, PNG, PDF, TXT or MD.')
    if uploaded.size == 0:
        raise ValidationError('The file is empty.')
    if uploaded.size > MAX_BYTES:
        raise ValidationError(f'The file is larger than {MAX_BYTES // (1024 * 1024)} MB.')

    # Look inside the file: a virus renamed to "cat.png" has the right name but the wrong bytes.
    try:
        if extension in IMAGE_TYPES:
            with Image.open(uploaded) as image:
                image.verify()  # raises if the image data is broken
                content_type = PILLOW_FORMATS.get(image.format)
            if content_type is None:
                raise ValidationError('This image format is not supported. Use JPG or PNG.')
            return content_type  # the real type, even if a PNG was named .jpg
        if extension in DOCUMENT_TYPES:
            if uploaded.read(5) != b'%PDF-':  # every PDF file starts with these bytes
                raise ValidationError('This is not a valid PDF file.')
            return 'application/pdf'
        uploaded.read().decode('utf-8')  # text files must be readable text
        return TEXT_TYPES[extension]
    except ValidationError:
        raise
    except Exception:  # Pillow or decode() failed: the content doesn't match the name
        raise ValidationError("The file's content doesn't match its type.")
    finally:
        uploaded.seek(0)  # rewind, so the file can be saved from the start afterwards

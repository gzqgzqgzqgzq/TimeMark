"""Small, deterministic retrieval baselines for the offline showcase."""

import base64
import hashlib
import re
import unicodedata
from dataclasses import dataclass
from io import BytesIO

import numpy as np
from PIL import Image


def _unit(vector: np.ndarray) -> list[float]:
    return (vector / (np.linalg.norm(vector) or 1.0)).tolist()


@dataclass
class LocalText:
    """Hash words and adjacent Chinese characters into a bag-of-terms vector."""

    dim: int

    def embed_query(self, text: str) -> list[float]:
        vector = np.zeros(self.dim, dtype=np.float32)
        normalized = unicodedata.normalize("NFKC", text).casefold()
        for token in re.findall(r"[\u3400-\u9fff]+|[^\W_\u3400-\u9fff]+", normalized):
            if "\u3400" <= token[0] <= "\u9fff":
                terms = list(token) + [token[i:i + 2] for i in range(len(token) - 1)]
            else:
                terms = [token]
            for term in terms:
                digest = hashlib.blake2b(term.encode(), digest_size=8).digest()
                vector[int.from_bytes(digest, "little") % self.dim] += 1
        return _unit(vector)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(text) for text in texts]


# Keep the same order for image bins and query terms.
_PALETTE = {
    "red|红": (226, 45, 44), "orange|橙": (251, 145, 30),
    "yellow|黄": (244, 220, 45), "green|绿": (45, 152, 60),
    "blue|蓝": (50, 97, 207), "purple|紫": (127, 55, 178),
    "pink|粉": (255, 160, 191), "brown|棕|褐": (121, 77, 41),
    "black|黑": (22, 22, 22), "white|白": (241, 241, 241),
    "gray|grey|灰": (127, 127, 127),
}


@dataclass
class LocalColors:
    """Compare photo palettes with color words. No remote URL fetching or model."""

    dim: int

    def __post_init__(self):
        if self.dim < len(_PALETTE):
            raise ValueError(f"Local color search requires MM_EMBED_DIMENSIONS >= {len(_PALETTE)}")

    def embed_text(self, text: str) -> list[float]:
        terms = set(re.findall(r"[a-z]+|[\u3400-\u9fff]", text.casefold()))
        vector = np.zeros(self.dim, dtype=np.float32)
        for i, labels in enumerate(_PALETTE):
            vector[i] = bool(terms.intersection(labels.split("|")))
        return _unit(vector)

    def embed_image_bytes(self, data: bytes, mime: str) -> list[float]:
        with Image.open(BytesIO(data)) as photo:
            sample = photo.convert("RGB").resize((32, 32))
            pixels = np.asarray(sample, dtype=np.float32).reshape(-1, 3)
        colors = np.array(list(_PALETTE.values()), dtype=np.float32)
        distance = ((pixels[:, None, :] - colors) ** 2).sum(axis=2)
        return _unit(np.bincount(distance.argmin(axis=1), minlength=self.dim))

    def embed_image(self, image: str) -> list[float]:
        header, _, encoded = image.partition(",")
        if not header.startswith("data:image/") or not header.endswith(";base64"):
            raise ValueError("Local image search requires image bytes or an image data URI")
        return self.embed_image_bytes(base64.b64decode(encoded, validate=True), header[5:-7])

    def embed_images(self, images: list[str]) -> list[list[float]]:
        return [self.embed_image(image) for image in images]

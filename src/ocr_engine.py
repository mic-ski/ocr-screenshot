from . import config


class OCREngine:
    """Base class for OCR backends. Swap EasyOCR for Tesseract or PaddleOCR
    by implementing this interface - no changes needed in index_folder.py."""

    def read(self, image_path: str) -> list[dict]:
        """
        Returns list of detected text blocks:
        [{"text": str, "confidence": float, "bbox": list}, ...]
        Empty list if nothing detected.
        """
        raise NotImplementedError


class EasyOCREngine(OCREngine):
    def __init__(self, languages=None, gpu=None):
        import easyocr
        self.reader = easyocr.Reader(
            languages if languages is not None else config.OCR_LANGUAGES,
            gpu=gpu if gpu is not None else config.OCR_GPU,
        )

    def read(self, image_path: str) -> list[dict]:
        results = self.reader.readtext(image_path)
        return [
            {"text": text, "confidence": conf, "bbox": bbox}
            for bbox, text, conf in results
        ]

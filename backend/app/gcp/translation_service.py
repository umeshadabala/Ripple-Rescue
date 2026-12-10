"""Google Cloud Translation adapter for multilingual emergency instructions (EN, TE, HI)."""

import asyncio
import logging
import re
from typing import Dict, List, Literal, Tuple

from pydantic import BaseModel

from backend.app.core.config import Settings
from backend.app.gcp.cloud_logging import log_structured

logger = logging.getLogger("ripple_rescue.translation")

SUPPORTED_LANGUAGES: Dict[str, str] = {
    "en": "English",
    "te": "Telugu",
    "hi": "Hindi",
}

# Deterministic token-preserving phrase dictionary for transparent offline/uncredentialed preview
OFFLINE_PHRASE_TEMPLATES: Dict[str, Dict[str, str]] = {
    "te": {
        "prefix": "[తెలుగు సూచన — సమీక్ష అవసరం]",
        "Relief Notice": "సహాయక సమాచారం",
        "Estimated arrival": "అంచనా చేరే సమయం",
        "minutes": "నిమిషాలు",
        "drinking water": "తాగునీరు",
        "food packs": "ఆహార ప్యాకెట్లు",
        "medical kits": "వైద్య కిట్లు",
    },
    "hi": {
        "prefix": "[हिन्दी निर्देश — मानवीय समीक्षा आवश्यक]",
        "Relief Notice": "राहत सूचना",
        "Estimated arrival": "अनुमानित आगमन",
        "minutes": "मिनट",
        "drinking water": "पेयजल",
        "food packs": "खाद्य पैकेट",
        "medical kits": "मेडिकल किट",
    },
}

NUMERIC_TOKEN_RE = re.compile(r"\b\d+(?:[.,]\d+)?\b")


class TranslationResult(BaseModel):
    original_text: str
    translated_text: str
    source_language: str
    target_language: str
    target_language_name: str
    preserved_numbers: List[str]
    numbers_preserved_intact: bool
    provider: Literal["google-cloud-translation", "deterministic-offline-preview"]
    machine_translated: bool = True
    requires_human_review: bool = True
    review_notice: str = "Machine-generated translation: verify names, addresses, quantities, and critical instructions with a fluent speaker before dispatch."


class CloudTranslationService:
    """Translates relief notifications while preserving quantities, dates, names, and coordinates."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    def enabled(self) -> bool:
        return bool(
            self.settings.cloud_translation_enabled and (self.settings.gcp_project_id or "").strip()
        )

    @staticmethod
    def _extract_numbers(text: str) -> List[str]:
        return NUMERIC_TOKEN_RE.findall(text)

    @staticmethod
    def _protect_tokens(text: str) -> Tuple[str, Dict[str, str]]:
        """Protect numbers, coordinates, and IDs using no-translate spans."""
        replacements: Dict[str, str] = {}
        pattern = re.compile(r"\b(?:PROP|INC|COMM|WH|VEH|HZ)-\w+\b|\b\d+(?:[.,:]\d+)?\b")

        def _sub(match: re.Match[str]) -> str:
            token = match.group(0)
            key = f"__RR_{len(replacements)}__"
            replacements[key] = token
            return key

        protected = pattern.sub(_sub, text)
        return protected, replacements

    @staticmethod
    def _restore_tokens(text: str, replacements: Dict[str, str]) -> str:
        restored = text
        for key, original in replacements.items():
            restored = restored.replace(key, original)
        return restored

    async def translate(
        self,
        text: str,
        target_language: str,
        source_language: str = "en",
    ) -> TranslationResult:
        lang = target_language.strip().lower()
        if lang not in SUPPORTED_LANGUAGES:
            raise ValueError(
                f"Unsupported language '{target_language}'. Supported: {list(SUPPORTED_LANGUAGES.keys())}"
            )
        cleaned = text.strip()
        nums = self._extract_numbers(cleaned)

        if lang == source_language.lower():
            return TranslationResult(
                original_text=cleaned,
                translated_text=cleaned,
                source_language=source_language,
                target_language=lang,
                target_language_name=SUPPORTED_LANGUAGES[lang],
                preserved_numbers=nums,
                numbers_preserved_intact=True,
                provider="google-cloud-translation"
                if self.settings.cloud_translation_enabled
                else "deterministic-offline-preview",
                machine_translated=False,
                requires_human_review=False,
                review_notice="Source and target language match; no machine translation applied.",
            )

        if self.settings.cloud_translation_enabled and (self.settings.gcp_project_id or "").strip():
            protected, token_map = self._protect_tokens(cleaned)
            try:

                def _call_translate() -> str:
                    from google.cloud import translate_v3

                    client = translate_v3.TranslationServiceClient()
                    parent = f"projects/{self.settings.gcp_project_id}/locations/global"
                    resp = client.translate_text(
                        request={
                            "parent": parent,
                            "contents": [protected],
                            "mime_type": "text/plain",
                            "source_language_code": source_language,
                            "target_language_code": lang,
                        }
                    )
                    if not resp.translations:
                        raise RuntimeError("Empty Cloud Translation response")
                    return str(resp.translations[0].translated_text)

                raw_translated = await asyncio.wait_for(
                    asyncio.to_thread(_call_translate), timeout=8.0
                )
                restored = self._restore_tokens(raw_translated, token_map)
                out_nums = self._extract_numbers(restored)
                intact = all(n in out_nums for n in nums)
                return TranslationResult(
                    original_text=cleaned,
                    translated_text=restored,
                    source_language=source_language,
                    target_language=lang,
                    target_language_name=SUPPORTED_LANGUAGES[lang],
                    preserved_numbers=nums,
                    numbers_preserved_intact=intact,
                    provider="google-cloud-translation",
                    machine_translated=True,
                    requires_human_review=True,
                )
            except Exception as exc:
                log_structured(
                    logger,
                    logging.WARNING,
                    "Cloud Translation failed; falling back to offline preview",
                    target_language=lang,
                    error=type(exc).__name__,
                )

        # Transparent deterministic offline fallback preserving all numbers/names/addresses
        dictionary = OFFLINE_PHRASE_TEMPLATES.get(lang, {})
        converted = cleaned
        for eng_phrase, localized in dictionary.items():
            if eng_phrase != "prefix":
                converted = re.sub(re.escape(eng_phrase), localized, converted, flags=re.IGNORECASE)
        prefix = dictionary.get("prefix", f"[{lang.upper()}]")
        translated = f"{prefix} {converted}"
        out_nums = self._extract_numbers(translated)
        return TranslationResult(
            original_text=cleaned,
            translated_text=translated,
            source_language=source_language,
            target_language=lang,
            target_language_name=SUPPORTED_LANGUAGES[lang],
            preserved_numbers=nums,
            numbers_preserved_intact=all(n in out_nums for n in nums),
            provider="deterministic-offline-preview",
            machine_translated=True,
            requires_human_review=True,
            review_notice=(
                "Cloud Translation credentials not configured; offline glossary preview generated. "
                "Human translation verification required before field dispatch."
            ),
        )

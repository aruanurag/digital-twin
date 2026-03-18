from __future__ import annotations

from ..config import settings
from .base import LLMProvider
from .mock import MockLLM
from .oci_gemini import OCIGeminiLLM


def build_llm() -> LLMProvider:
    if settings.llm_provider == "oci_gemini":
        return OCIGeminiLLM(
            endpoint=settings.oci_genai_endpoint,
            compartment_id=settings.oci_compartment_id,
            model_id=settings.oci_model_id,
            config_file=settings.oci_config_file,
            profile=settings.oci_profile,
            temperature=settings.oci_temperature,
            max_tokens=settings.oci_max_tokens,
        )
    return MockLLM()

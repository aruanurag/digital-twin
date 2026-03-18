from __future__ import annotations

from ..config import settings
from .local import LocalHashEmbedding
from .oci import OCIEmbedding
from .provider import EmbeddingProvider


def build_embedding() -> EmbeddingProvider:
    if settings.embedding_provider == "oci":
        model_id = settings.oci_embedding_model_id or settings.oci_model_id
        if model_id and not model_id.startswith("ocid1."):
            raise RuntimeError(
                "OCI_EMBEDDING_MODEL_ID must be an OCID (ocid1...). "
                "Use /api/models?capability=EMBEDDING to find the model OCID."
            )
        return OCIEmbedding(
            endpoint=settings.oci_genai_endpoint,
            compartment_id=settings.oci_compartment_id,
            model_id=model_id,
            config_file=settings.oci_config_file,
            profile=settings.oci_profile,
            truncate=settings.oci_embed_truncate,
            output_dimensions=settings.oci_embed_output_dimensions,
        )
    return LocalHashEmbedding()

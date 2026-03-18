from __future__ import annotations

from typing import List

import oci

from ..oci_auth import get_oci_config_and_signer

from .provider import EmbeddingProvider


class OCIEmbedding(EmbeddingProvider):
    name = "oci"

    def __init__(
        self,
        *,
        endpoint: str,
        compartment_id: str,
        model_id: str,
        config_file: str = "",
        profile: str = "",
        truncate: str = "END",
        output_dimensions: int | None = None,
    ) -> None:
        self.endpoint = endpoint
        self.compartment_id = compartment_id
        self.model_id = model_id
        self.config_file = config_file
        self.profile = profile
        self.truncate = truncate
        self.output_dimensions = output_dimensions
        self._client: oci.generative_ai_inference.GenerativeAiInferenceClient | None = None
        self.dim = output_dimensions or 0

    def _build_client(self) -> oci.generative_ai_inference.GenerativeAiInferenceClient:
        config, signer = get_oci_config_and_signer(
            config_file=self.config_file,
            profile=self.profile,
        )
        kwargs = {
            "retry_strategy": oci.retry.DEFAULT_RETRY_STRATEGY,
        }
        if self.endpoint:
            kwargs["service_endpoint"] = self.endpoint
        if signer:
            kwargs["signer"] = signer
        return oci.generative_ai_inference.GenerativeAiInferenceClient(config, **kwargs)

    def _client_instance(self) -> oci.generative_ai_inference.GenerativeAiInferenceClient:
        if self._client is None:
            self._client = self._build_client()
        return self._client

    def _embed(self, text: str, input_type: str) -> List[float]:
        from oci.generative_ai_inference.models import (  # pylint: disable=import-outside-toplevel
            EmbedTextDetails,
            OnDemandServingMode,
        )

        client = self._client_instance()

        kwargs = {
            "compartment_id": self.compartment_id,
            "inputs": [text],
            "serving_mode": OnDemandServingMode(model_id=self.model_id),
            "input_type": input_type,
            "truncate": self.truncate,
            "embedding_types": ["float"],
        }
        if self.output_dimensions is not None:
            kwargs["output_dimensions"] = self.output_dimensions

        details = EmbedTextDetails(**kwargs)

        try:
            response = client.embed_text(details)
            data = response.data
            embeddings = getattr(data, "embeddings", None)
            if embeddings:
                vector = embeddings[0]
                values = getattr(vector, "values", None)
                if values is not None:
                    if not self.dim and values:
                        self.dim = len(values)
                    return list(values)

            # Fallback: try to read from dict form
            try:
                payload = oci.util.to_dict(data)
            except Exception:
                payload = {}
            raw_embeddings = payload.get("embeddings")
            if isinstance(raw_embeddings, list) and raw_embeddings:
                first = raw_embeddings[0]
                if isinstance(first, dict) and "values" in first:
                    values = first.get("values") or []
                    if values:
                        if not self.dim and values:
                            self.dim = len(values)
                        return list(values)
                if isinstance(first, list):
                    values = first
                    if values:
                        if not self.dim and values:
                            self.dim = len(values)
                        return list(values)

            embeddings_by_type = payload.get("embeddings_by_type")
            if isinstance(embeddings_by_type, dict):
                floats = embeddings_by_type.get("float") or embeddings_by_type.get("FLOAT")
                if isinstance(floats, list) and floats:
                    first = floats[0]
                    if isinstance(first, list) and first:
                        if not self.dim and first:
                            self.dim = len(first)
                        return list(first)

            raise RuntimeError(
                f"OCI embedding returned no embeddings (model_id={self.model_id}, input_type={input_type}, payload={payload})"
            )
        except oci.exceptions.ServiceError as exc:  # pragma: no cover - runtime only
            raise RuntimeError(
                f"OCI embed failed: status={exc.status}, code={exc.code}, message={exc.message}"
            ) from exc

    def embed_document(self, text: str) -> List[float]:
        return self._embed(text, "SEARCH_DOCUMENT")

    def embed_query(self, text: str) -> List[float]:
        return self._embed(text, "SEARCH_QUERY")

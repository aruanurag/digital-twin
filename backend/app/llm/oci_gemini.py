from __future__ import annotations

from typing import Iterable

import oci

from ..oci_auth import get_oci_config_and_signer

from .base import LLMProvider, LLMResponse


class OCIGeminiLLM(LLMProvider):
    name = "oci_gemini"

    def __init__(
        self,
        *,
        endpoint: str,
        compartment_id: str,
        model_id: str,
        config_file: str = "",
        profile: str = "",
        temperature: float = 0.2,
        max_tokens: int = 512,
    ) -> None:
        self.endpoint = endpoint
        self.compartment_id = compartment_id
        self.model_id = model_id
        self.config_file = config_file
        self.profile = profile
        self.temperature = temperature
        self.max_tokens = max_tokens
        self._client: oci.generative_ai_inference.GenerativeAiInferenceClient | None = None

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

    @staticmethod
    def _extract_text(content_items: Iterable[object]) -> str:
        parts: list[str] = []
        for item in content_items:
            text = getattr(item, "text", None)
            if text:
                parts.append(text)
        return "\n".join(parts).strip()

    def generate(self, *, system: str, messages: list[str]) -> LLMResponse:
        client = self._client_instance()

        from oci.generative_ai_inference.models import (  # pylint: disable=import-outside-toplevel
            ChatDetails,
            GenericChatRequest,
            OnDemandServingMode,
            SystemMessage,
            TextContent,
            UserMessage,
        )

        user_text = messages[-1] if messages else ""
        chat_request = GenericChatRequest(
            api_format=GenericChatRequest.API_FORMAT_GENERIC,
            messages=[
                SystemMessage(content=[TextContent(text=system)]),
                UserMessage(content=[TextContent(text=user_text)]),
            ],
            temperature=self.temperature,
            max_tokens=self.max_tokens,
        )

        chat_details = ChatDetails(
            compartment_id=self.compartment_id,
            serving_mode=OnDemandServingMode(model_id=self.model_id),
            chat_request=chat_request,
        )

        try:
            response = client.chat(chat_details)
        except oci.exceptions.ServiceError as exc:  # pragma: no cover - runtime only
            raise RuntimeError(
                f"OCI chat failed: status={exc.status}, code={exc.code}, message={exc.message}"
            ) from exc

        data = response.data
        choices = getattr(getattr(data, "chat_response", None), "choices", None) or []
        if not choices:
            return LLMResponse(text="", sources=[])

        message = getattr(choices[0], "message", None)
        content_items = getattr(message, "content", []) if message else []
        text = self._extract_text(content_items)
        return LLMResponse(text=text, sources=[])

from __future__ import annotations

import os
from typing import Tuple

import oci


def get_oci_config_and_signer(
    *,
    config_file: str = "",
    profile: str = "",
) -> Tuple[dict, oci.signer.Signer | None]:
    if config_file or profile:
        config = oci.config.from_file(
            file_location=config_file or None,
            profile_name=profile or None,
        )
        return config, None

    try:
        config = oci.config.from_file()
        return config, None
    except Exception:
        if os.environ.get("OCI_RESOURCE_PRINCIPAL_VERSION"):
            signer = oci.auth.signers.get_resource_principals_signer()
            return {}, signer
        raise

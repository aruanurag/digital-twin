from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="", case_sensitive=False)

    app_name: str = "digital-twin"
    db_path: str = "data.db"
    db_backend: str = "sqlite"  # sqlite | adb
    adb_user: str = ""
    adb_password: str = ""
    adb_dsn: str = ""
    adb_wallet_dir: str = ""
    adb_wallet_password: str = ""
    adb_vector_dim: int = 1536
    llm_provider: str = "oci_gemini"  # mock | oci_gemini
    embedding_provider: str = "oci"  # local | oci
    oci_genai_endpoint: str = ""
    oci_genai_mgmt_endpoint: str = ""
    oci_compartment_id: str = ""
    oci_model_id: str = ""
    oci_embedding_model_id: str = ""
    oci_config_file: str = ""
    oci_profile: str = ""
    oci_temperature: float = 0.2
    oci_max_tokens: int = 2048
    oci_embed_truncate: str = "END"
    oci_embed_output_dimensions: int | None = None

    admin_user: str = ""
    admin_pass: str = ""


settings = Settings()

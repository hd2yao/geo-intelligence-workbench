from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    # 火山引擎 API
    volcengine_api_key: str
    volcengine_base_url: str = "https://ark.cn-beijing.volces.com/api/v3"

    # 模型配置
    doubao_model: str
    deepseek_model: str

    # 服务配置
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = False

    # 前端
    frontend_url: str = "http://localhost:5173"

    # 认证
    admin_token: str = "geo-admin"

    # 数据库
    database_url: str = "sqlite+aiosqlite:///./geo.db"


settings = Settings()

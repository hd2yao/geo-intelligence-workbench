import os


os.environ.setdefault("VOLCENGINE_API_KEY", "test-key-not-a-real-secret")
os.environ.setdefault("DOUBAO_MODEL", "test-doubao-model")
os.environ.setdefault("DEEPSEEK_MODEL", "test-deepseek-model")
os.environ.setdefault("ADMIN_TOKEN", "test-admin-token")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")


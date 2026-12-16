from config import Settings


def test_bucket_model_and_jwks_defaults():
    s = Settings(s3_bucket="from-neon", neon_ai_gateway_base_url="https://gw", forge_bucket=None,
                 forge_model=None, neon_auth_base_url="https://a/db/auth/", neon_auth_jwks_url=None)
    assert s.bucket == "from-neon"
    assert s.model == "gpt-oss-120b"
    assert s.jwks_url == "https://a/db/auth/.well-known/jwks.json"


def test_empty_variables_count_as_unset(monkeypatch):
    monkeypatch.setenv("FORGE_MODEL", "")
    monkeypatch.setenv("FORGE_MAX_PARALLEL", "")
    s = Settings()
    assert s.forge_model is None and s.forge_max_parallel == 3


def test_startup_problems_are_listed_together():
    broken = Settings(database_url=None, neon_auth_base_url=None, neon_auth_jwks_url=None,
                      forge_dev_no_auth=False, neon_ai_gateway_base_url=None, openai_api_key=None)
    assert len(broken.problems()) == 3
    ok = Settings(database_url="postgresql://x", forge_dev_no_auth=True, openai_api_key="k")
    assert ok.problems() == []

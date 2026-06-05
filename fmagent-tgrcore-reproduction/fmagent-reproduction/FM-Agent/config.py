import os

def _env_int(name, default):
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


_PROVIDER_DEFAULTS = {
    "deepseek": {
        "model": "deepseek-v4-flash",
        "base_url": "https://api.deepseek.com",
        "api_key_env": "DEEPSEEK_API_KEY",
    },
    "openrouter": {
        "model": "anthropic/claude-sonnet-4.6",
        "base_url": "https://openrouter.ai/api/v1",
        "api_key_env": "OPENROUTER_API_KEY",
    },
}


def _default_provider():
    if os.environ.get("FMAGENT_LLM_PROVIDER"):
        return os.environ["FMAGENT_LLM_PROVIDER"].strip().lower()
    if os.environ.get("DEEPSEEK_API_KEY") and not os.environ.get("OPENROUTER_API_KEY"):
        return "deepseek"
    return "openrouter"


LLM_PROVIDER = _default_provider()
_provider_profile = _PROVIDER_DEFAULTS.get(LLM_PROVIDER, _PROVIDER_DEFAULTS["openrouter"])

LLM_MODEL = os.environ.get("FMAGENT_LLM_MODEL", _provider_profile["model"])
LLM_BASE_URL = os.environ.get("FMAGENT_LLM_BASE_URL", _provider_profile["base_url"])
LLM_API_KEY_ENV = os.environ.get("FMAGENT_LLM_API_KEY_ENV", _provider_profile["api_key_env"])
LLM_API_KEY = os.environ.get(LLM_API_KEY_ENV, "")
LLM_OPENCODE_PROVIDER = os.environ.get("FMAGENT_OPENCODE_PROVIDER", LLM_PROVIDER)
LLM_OPENCODE_MODEL = os.environ.get(
    "FMAGENT_OPENCODE_MODEL",
    f"{LLM_OPENCODE_PROVIDER}/{LLM_MODEL}",
)

# Backward-compatible names used by old scripts and docs.
LLM_OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
LLM_OPENROUTER_API_BASE_URL = _PROVIDER_DEFAULTS["openrouter"]["base_url"]

MAX_SPC_ITER = _env_int("FMAGENT_MAX_SPC_ITER", 5)
GRANULARITY = _env_int("GRANULARITY", 40)
MAX_WORKERS = _env_int("MAX_WORKERS", 10)
OPENCODE_MAX_RETRIES = _env_int("OPENCODE_MAX_RETRIES", 5)
VALIDATOR_TIMEOUT_SECONDS = _env_int("FMAGENT_VALIDATOR_TIMEOUT_SECONDS", 2700)

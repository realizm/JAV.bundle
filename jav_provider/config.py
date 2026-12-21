import os
from copy import deepcopy


DEFAULT_CONFIG = {
    "series_as_collection": True,
    "proxy": "",
    "flaresolverr_url": "",
    "user_agent": "",
    "javlibrary_enabled": True,
    "javlibrary_cf_clearance": "",
    "dmm_enabled": True,
    "mgstage_enabled": True,
    "seesaawiki_enabled": True,
    "gfriends_enabled": True,
    "warashipornstars_enabled": True,
}


class ConfigManager:
    """Read provider settings from the process environment."""

    ENV_PREFIX = "JAV_"

    def load(self):
        config = deepcopy(DEFAULT_CONFIG)
        for key, default in DEFAULT_CONFIG.items():
            value = os.getenv(self.ENV_PREFIX + key.upper())
            if value is None:
                continue
            if isinstance(default, bool):
                config[key] = value.strip().lower() in (
                    "1", "true", "yes", "on")
            else:
                config[key] = value
        return config

    def get_all(self):
        return self.load()

    def get(self, key, default=None):
        return self.load().get(key, default)

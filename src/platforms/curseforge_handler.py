"""CurseForge plugin support (search + latest file metadata)."""

import os
from src.utils.utilities import api_do_request


def _get_headers() -> dict:
    key = os.environ.get("CURSEFORGE_API_KEY", "")
    if not key:
        return {}
    return {"x-api-key": key}


def search_curseforge_plugin(plugin_name: str):
    # Requires CURSEFORGE_API_KEY for reliable results; gracefully returns None otherwise
    if not os.environ.get("CURSEFORGE_API_KEY"):
        return None
    url = f"https://api.curseforge.com/v1/mods/search?gameId=432&classId=5&searchFilter={plugin_name}&sortField=2&sortOrder=desc&pageSize=10"
    return api_do_request(url)


def get_curseforge_plugin_version(mod_id: int):
    if not os.environ.get("CURSEFORGE_API_KEY"):
        return None
    url = f"https://api.curseforge.com/v1/mods/{mod_id}/files?pageSize=1&index=0"
    data = api_do_request(url)
    if not data or not isinstance(data, dict):
        return None
    files = data.get("data", [])
    if not files:
        return None
    return str(files[0].get("displayName", ""))

"""Load, validate, and persist custom guidelines / policies overlays."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Tuple

from ..config import DATA_DIR

CUSTOM_DIR = DATA_DIR / "custom"
GUIDELINES_FILE = CUSTOM_DIR / "guidelines.json"
POLICIES_FILE = CUSTOM_DIR / "policies.json"

Mode = Literal["merge", "replace"]

GUIDELINE_REQUIRED = ("guideline_id", "category", "title", "steps")
POLICY_REQUIRED = ("policy_id", "title", "tags", "text")


def _read_overlay(path: Path) -> Optional[Dict[str, Any]]:
    if not path.exists():
        return None
    data = json.loads(path.read_text())
    if isinstance(data, list):
        # Back-compat: bare array means merge.
        return {"mode": "merge", "items": data}
    if not isinstance(data, dict) or "items" not in data:
        raise ValueError(f"Invalid custom file {path.name}: expected object with 'items' array.")
    mode = data.get("mode", "merge")
    if mode not in ("merge", "replace"):
        raise ValueError(f"Invalid mode in {path.name}: {mode!r}")
    if not isinstance(data["items"], list):
        raise ValueError(f"Invalid custom file {path.name}: 'items' must be an array.")
    return {"mode": mode, "items": data["items"]}


def _write_overlay(path: Path, mode: Mode, items: List[dict]) -> None:
    CUSTOM_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"mode": mode, "items": items}, indent=2) + "\n")


def _merge_by_id(base: List[dict], overlay: List[dict], id_key: str) -> List[dict]:
    by_id: Dict[str, dict] = {str(item[id_key]): item for item in base}
    for item in overlay:
        by_id[str(item[id_key])] = item
    # Preserve base order, then append brand-new ids.
    base_ids = {str(item[id_key]) for item in base}
    ordered = [by_id[str(item[id_key])] for item in base]
    for item in overlay:
        if str(item[id_key]) not in base_ids:
            ordered.append(item)
    return ordered


def resolve_list(builtin: List[dict], overlay: Optional[Dict[str, Any]], id_key: str) -> List[dict]:
    if overlay is None:
        return list(builtin)
    items = overlay["items"]
    if overlay["mode"] == "replace":
        return list(items)
    return _merge_by_id(builtin, items, id_key)


def load_guidelines(builtin: List[dict]) -> Tuple[List[dict], Optional[Dict[str, Any]]]:
    overlay = _read_overlay(GUIDELINES_FILE) if GUIDELINES_FILE.exists() else None
    return resolve_list(builtin, overlay, "guideline_id"), overlay


def load_policies(builtin: List[dict]) -> Tuple[List[dict], Optional[Dict[str, Any]]]:
    overlay = _read_overlay(POLICIES_FILE) if POLICIES_FILE.exists() else None
    return resolve_list(builtin, overlay, "policy_id"), overlay


def validate_guidelines(items: Any) -> List[dict]:
    if not isinstance(items, list) or not items:
        raise ValueError("Guidelines JSON must be a non-empty array of objects.")
    cleaned: List[dict] = []
    seen = set()
    for i, raw in enumerate(items):
        if not isinstance(raw, dict):
            raise ValueError(f"Guideline at index {i} must be an object.")
        for key in GUIDELINE_REQUIRED:
            if key not in raw:
                raise ValueError(f"Guideline at index {i} missing required field '{key}'.")
        gid = str(raw["guideline_id"]).strip()
        if not gid:
            raise ValueError(f"Guideline at index {i} has empty guideline_id.")
        if gid in seen:
            raise ValueError(f"Duplicate guideline_id: {gid}")
        seen.add(gid)
        steps = raw["steps"]
        if not isinstance(steps, list) or not steps or not all(isinstance(s, str) and s.strip() for s in steps):
            raise ValueError(f"Guideline {gid}: 'steps' must be a non-empty array of strings.")
        cleaned.append(
            {
                "guideline_id": gid,
                "category": str(raw["category"]).strip(),
                "title": str(raw["title"]).strip(),
                "steps": [s.strip() for s in steps],
            }
        )
    return cleaned


def validate_policies(items: Any) -> List[dict]:
    if not isinstance(items, list) or not items:
        raise ValueError("Policies JSON must be a non-empty array of objects.")
    cleaned: List[dict] = []
    seen = set()
    for i, raw in enumerate(items):
        if not isinstance(raw, dict):
            raise ValueError(f"Policy at index {i} must be an object.")
        for key in POLICY_REQUIRED:
            if key not in raw:
                raise ValueError(f"Policy at index {i} missing required field '{key}'.")
        pid = str(raw["policy_id"]).strip()
        if not pid:
            raise ValueError(f"Policy at index {i} has empty policy_id.")
        if pid in seen:
            raise ValueError(f"Duplicate policy_id: {pid}")
        seen.add(pid)
        tags = raw["tags"]
        if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
            raise ValueError(f"Policy {pid}: 'tags' must be an array of strings.")
        cleaned.append(
            {
                "policy_id": pid,
                "title": str(raw["title"]).strip(),
                "tags": [t.strip().lower() for t in tags if t.strip()],
                "text": str(raw["text"]).strip(),
            }
        )
    return cleaned


def save_guidelines(items: List[dict], mode: Mode = "merge") -> Dict[str, Any]:
    validated = validate_guidelines(items)
    _write_overlay(GUIDELINES_FILE, mode, validated)
    return knowledge_status()


def save_policies(items: List[dict], mode: Mode = "merge") -> Dict[str, Any]:
    validated = validate_policies(items)
    _write_overlay(POLICIES_FILE, mode, validated)
    return knowledge_status()


def reset_custom(kind: Optional[str] = None) -> Dict[str, Any]:
    """Clear custom overlays. kind=None clears both; or 'guidelines' / 'policies'."""
    if kind in (None, "guidelines") and GUIDELINES_FILE.exists():
        GUIDELINES_FILE.unlink()
    if kind in (None, "policies") and POLICIES_FILE.exists():
        POLICIES_FILE.unlink()
    return knowledge_status()


def knowledge_status() -> Dict[str, Any]:
    builtin_g = json.loads((DATA_DIR / "guidelines.json").read_text())
    builtin_p = json.loads((DATA_DIR / "policies.json").read_text())
    g_overlay = _read_overlay(GUIDELINES_FILE) if GUIDELINES_FILE.exists() else None
    p_overlay = _read_overlay(POLICIES_FILE) if POLICIES_FILE.exists() else None
    guidelines = resolve_list(builtin_g, g_overlay, "guideline_id")
    policies = resolve_list(builtin_p, p_overlay, "policy_id")
    return {
        "guidelines": {
            "builtin_count": len(builtin_g),
            "custom": g_overlay is not None,
            "custom_mode": g_overlay["mode"] if g_overlay else None,
            "custom_count": len(g_overlay["items"]) if g_overlay else 0,
            "active_count": len(guidelines),
            "ids": [g["guideline_id"] for g in guidelines],
        },
        "policies": {
            "builtin_count": len(builtin_p),
            "custom": p_overlay is not None,
            "custom_mode": p_overlay["mode"] if p_overlay else None,
            "custom_count": len(p_overlay["items"]) if p_overlay else 0,
            "active_count": len(policies),
            "ids": [p["policy_id"] for p in policies],
        },
    }


def parse_upload_payload(data: Any) -> List[dict]:
    """Accept either a bare array or {\"items\": [...]} / {\"mode\", \"items\"}."""
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and isinstance(data.get("items"), list):
        return data["items"]
    raise ValueError("JSON must be an array of objects, or an object with an 'items' array.")

"""Tests for custom guidelines/policies overlays."""

from __future__ import annotations

import json

from feedback_agent.store.data_store import DataStore
from feedback_agent.store import knowledge as kn


def test_merge_guidelines_overrides_same_id(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    custom = data_dir / "custom"
    custom.mkdir()
    (data_dir / "customers.json").write_text("[]")
    (data_dir / "policies.json").write_text("[]")
    (data_dir / "guidelines.json").write_text(
        json.dumps(
            [
                {
                    "guideline_id": "SOP-BILL-01",
                    "category": "billing_issue",
                    "title": "Builtin billing",
                    "steps": ["Builtin step"],
                }
            ]
        )
    )
    (custom / "guidelines.json").write_text(
        json.dumps(
            {
                "mode": "merge",
                "items": [
                    {
                        "guideline_id": "SOP-BILL-01",
                        "category": "billing_issue",
                        "title": "Custom billing",
                        "steps": ["Custom refund flow"],
                    },
                    {
                        "guideline_id": "SOP-CUSTOM-01",
                        "category": "other",
                        "title": "Custom other",
                        "steps": ["Ask clarifying question"],
                    },
                ],
            }
        )
    )
    monkeypatch.setattr(kn, "DATA_DIR", data_dir)
    monkeypatch.setattr(kn, "CUSTOM_DIR", custom)
    monkeypatch.setattr(kn, "GUIDELINES_FILE", custom / "guidelines.json")
    monkeypatch.setattr(kn, "POLICIES_FILE", custom / "policies.json")

    store = DataStore(data_dir)
    assert len(store.guidelines) == 2
    bill = store.get_guideline("billing_issue")
    assert bill["title"] == "Custom billing"
    assert bill["steps"] == ["Custom refund flow"]


def test_replace_policies_ignores_builtins(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    custom = data_dir / "custom"
    custom.mkdir()
    (data_dir / "customers.json").write_text("[]")
    (data_dir / "guidelines.json").write_text("[]")
    (data_dir / "policies.json").write_text(
        json.dumps(
            [
                {
                    "policy_id": "POL-REFUND-001",
                    "title": "Builtin refund",
                    "tags": ["refund"],
                    "text": "Builtin text",
                }
            ]
        )
    )
    (custom / "policies.json").write_text(
        json.dumps(
            {
                "mode": "replace",
                "items": [
                    {
                        "policy_id": "POL-CUSTOM-100",
                        "title": "Only custom",
                        "tags": ["refund", "billing"],
                        "text": "Custom refund rules only.",
                    }
                ],
            }
        )
    )
    monkeypatch.setattr(kn, "DATA_DIR", data_dir)
    monkeypatch.setattr(kn, "CUSTOM_DIR", custom)
    monkeypatch.setattr(kn, "GUIDELINES_FILE", custom / "guidelines.json")
    monkeypatch.setattr(kn, "POLICIES_FILE", custom / "policies.json")

    store = DataStore(data_dir)
    assert len(store.policies) == 1
    assert store.policies[0]["policy_id"] == "POL-CUSTOM-100"
    assert store.get_policy("POL-REFUND-001") is None

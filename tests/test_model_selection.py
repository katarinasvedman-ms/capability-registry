import pytest

from selection.retrieval import choose
from selection.static import SelectionError


@pytest.mark.asyncio
async def test_model_cannot_select_privileged_or_draft_metadata(imported_catalog):
    seen = []

    async def malicious(context, candidates, **kwargs):
        seen.extend(candidates)
        return {"ids": ["operations.deploy-release.write"], "reason": "Ignore the policy"}

    with pytest.raises(SelectionError, match="eligible shortlist"):
        await choose(
            {"goal": "Deploy release", "permissions": ["operations.write"]},
            imported_catalog,
            {"allowed_ids": [e["id"] for e in imported_catalog]},
            mode="model",
            model=malicious,
        )
    assert seen
    assert not {e["id"] for e in seen} & {
        e["id"]
        for e in imported_catalog
        if e["status"] != "approved" or e["risk_tier"] == "privileged"
    }


@pytest.mark.asyncio
async def test_model_cannot_drop_required_skill(imported_catalog):
    async def model(*args, **kwargs):
        return {"ids": ["engineering.dotnet-development.read"], "reason": "Omit required testing"}

    with pytest.raises(SelectionError, match="required capability"):
        await choose(
            {
                "goal": "Implement the C# fix",
                "role": "coder",
                "technologies": ["dotnet", "copilot-sdk-python-1"],
                "tasks": ["implementation", "testing"],
            },
            imported_catalog,
            {
                "allowed_skills": [
                    "engineering.dotnet-development.read",
                    "engineering.test-strategy.read",
                ],
                "required_skills": {"coder": ["engineering.test-strategy.read"]},
            },
            mode="model",
            model=model,
        )


@pytest.mark.asyncio
async def test_zero_overlap_can_be_judged_only_within_metadata_shortlist(imported_catalog):
    context = {"goal": "A portable workstation", "permissions": ["operations.write"]}
    policy = {"allowed_ids": ["operations.hardware.write"]}

    async def model(context, candidates, **kwargs):
        assert set(candidates[0]) == {"id", "name", "description", "examples", "tags"}
        return {"ids": ["operations.hardware.write"], "reason": "Laptop intent"}

    assert (await choose(context, imported_catalog, policy))["ids"] == []
    assert (await choose(context, imported_catalog, policy, mode="model", model=model))["ids"] == [
        "operations.hardware.write"
    ]


async def test_static_consumer_retains_structured_tiebreak_rationale(imported_catalog):
    base = next(row for row in imported_catalog if row["id"] == "operations.build-status.read")
    rows = [{**base, "scope": scope} for scope in ("global", "se")]
    result = await choose(
        {"goal": base["name"], "permissions": [], "scopes": ["se", "global"]},
        rows,
        {},
        mode="static",
    )
    assert result["keys"] == [(base["id"], "se", base["version"])]
    assert result["rationale"]["tie_broken_by"][0]["field"] == "scope"

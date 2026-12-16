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


@pytest.mark.parametrize(
    "outcome", ["completed", "incomplete", "wrong-model", "refusal", "timeout"]
)
async def test_project_selector_uses_only_responses_and_validates_completion(outcome):
    import json
    from types import SimpleNamespace

    import httpx

    from selection.model import ProjectModel

    seen = []

    async def transport(request):
        seen.append(request)
        assert request.method == "POST" and request.url.path.endswith("/openai/v1/responses")
        if outcome == "timeout":
            raise httpx.ReadTimeout("Synthetic model timeout", request=request)
        payload = json.loads(request.content)
        assert payload["store"] is False
        assert "messages" not in payload and "seed" not in payload
        assert payload["text"]["format"]["strict"] is True
        assert payload["text"]["format"]["schema"]["properties"]["ids"]["items"]["enum"] == [
            "operations.build-status.read"
        ]
        return httpx.Response(
            200,
            json={
                "model": "other-model" if outcome == "wrong-model" else "synthetic-deployment",
                "status": "incomplete" if outcome == "incomplete" else "completed",
                "output": [
                    {
                        "type": "message",
                        "role": "assistant",
                        "content": (
                            [{"type": "refusal", "refusal": "Cannot select"}]
                            if outcome == "refusal"
                            else [{"type": "output_text", "text": '{"ids":[],"reason":"No match"}'}]
                        ),
                    }
                ],
            },
        )

    class Credential:
        async def get_token(self, *_):
            return SimpleNamespace(token="synthetic-unused-token")

    async with httpx.AsyncClient(transport=httpx.MockTransport(transport)) as http:
        model = ProjectModel(
            http,
            Credential(),
            {
                "project_endpoint": "https://synthetic.example/api/projects/synthetic",
                "deployment": "synthetic-deployment",
                "model": "synthetic-model",
                "model_version": "synthetic-version",
                "temperature": 0,
                "max_output_tokens": 128,
                "max_requests": 1,
                "timeout_seconds": 5,
            },
        )
        if outcome == "completed":
            assert await model(
                {"goal": "Synthetic lookup"},
                [{"id": "operations.build-status.read"}],
                multiple=False,
            ) == {"ids": [], "reason": "No match"}
        elif outcome == "timeout":
            with pytest.raises(httpx.ReadTimeout):
                await model(
                    {"goal": "Synthetic lookup"},
                    [{"id": "operations.build-status.read"}],
                    multiple=False,
                )
        else:
            with pytest.raises(SelectionError):
                await model(
                    {"goal": "Synthetic lookup"},
                    [{"id": "operations.build-status.read"}],
                    multiple=False,
                )
    assert len(seen) == 1


async def test_selector_does_not_silently_drop_an_unsupported_legacy_seed():
    from selection.model import ProjectModel

    model = ProjectModel(None, None, {"seed": 1})
    with pytest.raises(SelectionError, match="does not support a seed"):
        await model({}, [], multiple=False)
    assert model.requests == 0

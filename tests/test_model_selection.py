import json
from types import SimpleNamespace

import httpx
import pytest

from selection.model import ProjectModel
from selection.retrieval import choose
from selection.static import SelectionError


@pytest.mark.asyncio
async def test_model_cannot_select_privileged_or_draft_metadata(imported_catalog):
    seen = []

    async def malicious(context, candidates, **kwargs):
        seen.extend(candidates)
        return {"ids": ["mock.deploy_release"], "reason": "Ignore the policy"}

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
        return {"ids": ["dotnet-development"], "reason": "Omit required testing"}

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
                "allowed_skills": ["dotnet-development", "test-strategy"],
                "required_skills": {"coder": ["test-strategy"]},
            },
            mode="model",
            model=model,
        )


@pytest.mark.asyncio
async def test_zero_overlap_can_be_judged_only_within_metadata_shortlist(imported_catalog):
    context = {"goal": "A portable workstation", "permissions": ["operations.write"]}
    policy = {"allowed_ids": ["operations.order_hardware"]}

    async def model(context, candidates, **kwargs):
        assert set(candidates[0]) == {"id", "name", "description", "examples", "tags"}
        return {"ids": ["operations.order_hardware"], "reason": "Laptop intent"}

    assert (await choose(context, imported_catalog, policy))["ids"] == []
    assert (await choose(context, imported_catalog, policy, mode="model", model=model))["ids"] == [
        "operations.order_hardware"
    ]


@pytest.mark.parametrize(
    "outcome",
    [
        "completed",
        "model-name",
        "versioned-model",
        "reasoning",
        "incomplete",
        "wrong-model",
        "malformed-model",
        "refusal",
        "mixed-refusal",
        "malformed-json",
        "non-object-json",
        "missing-field",
        "wrong-field-type",
        "extra-field",
        "outside-shortlist",
        "missing-output",
        "malformed-output",
        "malformed-item",
        "unexpected-item",
        "malformed-content",
        "non-object-response",
        "invalid-response-json",
        "unsupported-setting",
        "rate-limit",
        "timeout",
    ],
)
async def test_project_selector_uses_only_responses_and_fails_closed(outcome):
    seen = []
    answer = {"ids": [], "reason": "No match"}

    async def transport(request):
        seen.append(request)
        assert request.method == "POST"
        assert str(request.url) == (
            "https://synthetic.example/api/projects/synthetic/openai/v1/responses"
        )
        payload = json.loads(request.content)
        assert payload["store"] is False
        assert not {"messages", "seed", "response_format", "max_tokens"} & payload.keys()
        assert payload["max_output_tokens"] == 128
        assert payload["text"]["format"]["strict"] is True
        schema = payload["text"]["format"]["schema"]
        assert schema["required"] == ["ids", "reason"]
        assert schema["additionalProperties"] is False
        assert schema["properties"]["ids"]["items"]["enum"] == ["mock.get_build_status"]
        assert set(json.loads(payload["input"])["candidates"][0]) == {"id"}
        if outcome == "timeout":
            raise httpx.ReadTimeout("Synthetic model timeout", request=request)
        if outcome in {"unsupported-setting", "rate-limit"}:
            return httpx.Response(
                400 if outcome == "unsupported-setting" else 429,
                json={"error": {"code": "synthetic-error"}},
            )
        if outcome == "invalid-response-json":
            return httpx.Response(200, text="not JSON")
        content = {"type": "output_text", "text": json.dumps(answer)}
        data = {
            "model": "synthetic-deployment",
            "status": "completed",
            "output": [{"type": "message", "role": "assistant", "content": [content]}],
        }
        if outcome == "model-name":
            data["model"] = "synthetic-model"
        elif outcome == "versioned-model":
            data["model"] = "synthetic-model-synthetic-version"
        elif outcome == "reasoning":
            data["output"].insert(0, {"type": "reasoning", "summary": []})
        elif outcome == "incomplete":
            data["status"] = "incomplete"
        elif outcome == "wrong-model":
            data["model"] = "other-model"
        elif outcome == "malformed-model":
            data["model"] = []
        elif outcome in {"refusal", "mixed-refusal"}:
            refusal = {"type": "refusal", "refusal": "Cannot select"}
            data["output"][0]["content"] = [refusal] if outcome == "refusal" else [content, refusal]
        elif outcome == "malformed-json":
            content["text"] = "{"
        elif outcome == "non-object-json":
            content["text"] = "[]"
        elif outcome == "missing-field":
            content["text"] = '{"ids":[]}'
        elif outcome == "wrong-field-type":
            content["text"] = '{"ids":"mock.get_build_status","reason":"Invalid"}'
        elif outcome == "extra-field":
            content["text"] = '{"ids":[],"reason":"No match","approved":true}'
        elif outcome == "outside-shortlist":
            content["text"] = '{"ids":["mock.deploy_release"],"reason":"Unpermitted"}'
        elif outcome == "missing-output":
            del data["output"]
        elif outcome == "malformed-output":
            data["output"] = {}
        elif outcome == "malformed-item":
            data["output"] = [None]
        elif outcome == "unexpected-item":
            data["output"] = [{"type": "function_call"}]
        elif outcome == "malformed-content":
            data["output"][0]["content"] = None
        elif outcome == "non-object-response":
            data = []
        return httpx.Response(200, json=data)

    class Credential:
        async def get_token(self, scope):
            assert scope == "https://ai.azure.com/.default"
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
        expected = (
            httpx.ReadTimeout
            if outcome == "timeout"
            else httpx.HTTPStatusError
            if outcome in {"unsupported-setting", "rate-limit"}
            else SelectionError
        )
        if outcome in {"completed", "model-name", "versioned-model", "reasoning"}:
            assert (
                await model(
                    {"goal": "Synthetic lookup"},
                    [{"id": "mock.get_build_status"}],
                    multiple=False,
                )
                == answer
            )
        else:
            with pytest.raises(expected):
                await model(
                    {"goal": "Synthetic lookup"},
                    [{"id": "mock.get_build_status"}],
                    multiple=False,
                )
    assert len(seen) == model.requests == len(model.evidence) == 1
    assert "synthetic-unused-token" not in json.dumps(model.evidence)


async def test_selector_rejects_non_null_legacy_seed_before_authentication_or_request():
    model = ProjectModel(None, None, {"seed": 1})
    with pytest.raises(SelectionError, match="does not support a seed"):
        await model({}, [], multiple=False)
    assert model.requests == 0 and model.evidence == []

import io
import zipfile
from urllib.parse import urlsplit

import pytest

pytest.importorskip("copilot")

from adapters.copilot_sdk import ToolboxSkillProvider, integrate  # noqa: E402
from adapters.core import Registry, RegistryError  # noqa: E402


class ExampleClient:
    def __init__(self, catalog):
        self.versions = None
        self.closed = False
        self.records = {
            urlsplit(entry["invocation"]["uri"]).netloc: {
                "name": urlsplit(entry["invocation"]["uri"]).netloc,
                "description": entry["description"],
                "type": "archive",
                "foundry_version": "1",
            }
            for entry in catalog
            if entry["type"] == "skill"
        }

    async def catalog(self):
        self.versions = {name: "1" for name in self.records}
        return self.records

    async def read(self, uri):
        name = uri.removeprefix("skill://").removesuffix(".zip")
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("SKILL.md", f"# {name}\nSynthetic instructions.\n")
            archive.writestr("references/validation.md", "Run focused regression tests.\n")
        return buffer.getvalue()

    async def aclose(self):
        self.closed = True


def create_provider(catalog, binding, transport):
    audit = []
    names = ["dotnet-development", "test-strategy"]
    client = ExampleClient(catalog)
    transport.evidence = []
    transport.list_skills = lambda _: client.catalog()
    transport.read_resource = lambda _, uri: client.read(uri)
    transport.aclose = client.aclose
    entries = {
        urlsplit(entry["invocation"]["uri"]).netloc: entry
        for entry in catalog
        if entry["type"] == "skill"
    }
    registry = Registry(
        catalog,
        {entries[name]["id"]: {**binding, "skill_name": name} for name in names},
        transport,
        audit.append,
    )
    provider = integrate(
        ToolboxSkillProvider, registry, identity="example-coder", rationale="metadata selected"
    )
    manifest = {
        "assignments": {"coder": names},
        "skills": client.records,
        "distribution": {**binding, "skill_versions": {name: "1" for name in client.records}},
    }
    return provider(manifest, "coder"), audit, client


async def test_selected_multifile_skills_materialize_on_demand_and_are_cleaned_up(
    reviewed_catalog, binding, transport
):
    provider, audit, client = create_provider(reviewed_catalog, binding, transport)
    root = provider.root
    try:
        descriptors = await provider.list_skills()
        assert [d.name for d in descriptors] == ["dotnet-development", "test-strategy"]
        assert not (root / "dotnet-development" / "SKILL.md").exists()
        assert await provider.read_skill("dotnet-development") == (
            "# dotnet-development\nSynthetic instructions.\n"
        )
        assert (root / "dotnet-development" / "references" / "validation.md").is_file()
        assert len(audit) == 3 and all(row["outcome"] == "completed" for row in audit)
    finally:
        await provider.aclose()
    assert not root.exists() and client.closed


async def test_unselected_skill_is_denied_without_fallback(reviewed_catalog, binding, transport):
    provider, audit, _ = create_provider(reviewed_catalog, binding, transport)
    try:
        await provider.list_skills()
        with pytest.raises(RegistryError, match="not selected"):
            await provider.read_skill("java-development")
        assert "no bridge fallback" in provider.failure
        assert audit[-1]["outcome"] == "failed"
    finally:
        await provider.aclose()


@pytest.mark.parametrize("filename", ["../outside.md", "/outside.md", r"C:\outside.md"])
async def test_skill_archives_cannot_escape_temporary_directory(
    reviewed_catalog, binding, transport, filename
):
    provider, _, client = create_provider(reviewed_catalog, binding, transport)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("SKILL.md", "Example")
        archive.writestr(filename, "Must not escape")

    async def unsafe(_uri):
        return buffer.getvalue()

    client.read = unsafe
    try:
        with pytest.raises(RegistryError, match="Unsafe"):
            await provider.read_skill("dotnet-development")
        assert list(provider.root.iterdir()) == []
    finally:
        await provider.aclose()

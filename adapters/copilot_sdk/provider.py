from __future__ import annotations

import asyncio
import io
import re
import stat
import tempfile
import zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

from adapters.core import RegistryError
from capability_registry import capability_key


class ToolboxSkillProvider:
    """Materialize selected pinned skills in a private, temporary SDK directory."""

    def __init__(self, manifest, role, *, client_factory, deadline=24):
        self.manifest = manifest
        self.names = frozenset(manifest["assignments"][role])
        if not self.names or any(
            not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name) for name in self.names
        ):
            raise RegistryError("Invalid selected skill names")
        self.distribution = manifest["distribution"]
        if not self.names <= manifest["skills"].keys():
            raise RegistryError("Selected skill absent from manifest")
        self.client = client_factory(self.distribution)
        self.temporary = tempfile.TemporaryDirectory(prefix="capability-skills-")
        self.root = Path(self.temporary.name)
        self.deadline, self.lock = deadline, asyncio.Lock()
        self.failure = None

    def raise_if_failed(self):
        if self.failure:
            raise RegistryError(self.failure)

    def fail(self, operation, name=None, reason=None):
        self.failure = f"Skill {operation} failed; no bridge fallback ({name or ''}: {reason})"

    async def read_skill(self, name):
        try:
            async with asyncio.timeout(self.deadline), self.lock:
                self.raise_if_failed()
                if name not in self.names:
                    raise RegistryError("Skill not selected")
                directory = self.root / name
                instructions = directory / "SKILL.md"
                if instructions.is_file():
                    return instructions.read_text(encoding="utf-8")
                kind = self.manifest["skills"][name]["type"]
                if kind not in {"archive", "skill-md"}:
                    raise RegistryError("Unsupported skill format")
                uri = f"skill://{name}.zip" if kind == "archive" else f"skill://{name}/SKILL.md"
                content = await self.client.read(uri)
                if len(content) > 20 * 1024 * 1024:
                    raise RegistryError("Skill content exceeds limit")
                files = {"SKILL.md": content}
                if kind == "archive":
                    files = {}
                    with zipfile.ZipFile(io.BytesIO(content)) as archive:
                        if len(archive.infolist()) > 1024:
                            raise RegistryError("Too many skill files")
                        total = 0
                        for item in archive.infolist():
                            path = PurePosixPath(item.filename)
                            total += item.file_size
                            if (
                                path.is_absolute()
                                or not path.parts
                                or ".." in path.parts
                                or "\\" in item.filename
                                or ":" in item.filename
                                or stat.S_ISLNK(item.external_attr >> 16)
                                or total > 20 * 1024 * 1024
                            ):
                                raise RegistryError("Unsafe skill archive")
                            if not item.is_dir():
                                key = str(path)
                                if key.casefold() in {p.casefold() for p in files}:
                                    raise RegistryError("Duplicate skill archive path")
                                files[key] = archive.read(item)
                if "SKILL.md" not in files:
                    raise RegistryError("Skill instructions missing")
                text = files["SKILL.md"].decode("utf-8")
                for relative, data in files.items():
                    target = directory / relative
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(data)
                return text
        except BaseException as error:
            self.fail("read", name, type(error).__name__)
            raise

    async def aclose(self):
        try:
            await self.client.aclose()
        finally:
            self.temporary.cleanup()


class RegistrySkillClient:
    def __init__(self, transport, binding):
        self.transport, self.binding = transport, binding
        self.versions = None

    async def catalog(self):
        records = await self.transport.list_skills(self.binding)
        self.versions = {name: record["foundry_version"] for name, record in records.items()}
        return records

    async def read(self, uri):
        return await self.transport.read_resource(self.binding, uri)

    def metrics(self):
        calls = self.transport.evidence
        return {
            "calls": calls,
            "bytes": sum(row["bytes"] for row in calls),
            "cache_hits": 0,
            "cache_bytes": 0,
        }

    async def aclose(self):
        await self.transport.aclose()


def integrate(provider_type, registry, *, identity, rationale):
    """Add registry authorization, pin checks and audit to a skill provider."""
    from copilot import SkillProviderDescriptor

    class CoreSkillProvider(provider_type):
        def __init__(self, manifest, role, **kwargs):
            if "client_factory" in kwargs:
                raise RegistryError("The integrated provider uses the shared registry transport")
            super().__init__(
                manifest,
                role,
                client_factory=lambda binding: RegistrySkillClient(registry.transport, binding),
                **kwargs,
            )
            self.registry_entries = {
                urlsplit(entry["invocation"]["uri"]).netloc: entry
                for entry in registry.list()
                if entry["type"] == "skill"
            }
            if not self.names <= self.registry_entries.keys():
                raise RegistryError("Selected skill absent from the registry")
            self.candidates = [
                capability_key(self.registry_entries[name]) for name in sorted(self.names)
            ]

        async def list_skills(self):
            try:
                async with asyncio.timeout(self.deadline), self.lock:
                    self.raise_if_failed()
                    records = await self.client.catalog()
                    if self.client.versions != self.distribution["skill_versions"]:
                        raise RegistryError("Pinned Toolbox references changed")
                    descriptors = []
                    for name in sorted(self.names):
                        expected = self.manifest["skills"][name]
                        if records.get(name) != {key: expected[key] for key in records[name]}:
                            raise RegistryError("Pinned discovery metadata changed")

                        async def describe(entry, binding, name=name):
                            if entry["description"] != records[name]["description"]:
                                raise RegistryError("Contract and pinned discovery disagree")
                            return SkillProviderDescriptor(
                                name=name,
                                description=entry["description"],
                                directory=str(self.root / name),
                            )

                        descriptors.append(
                            await registry.execute(
                                self.candidates,
                                capability_key(self.registry_entries[name]),
                                identity,
                                rationale,
                                describe,
                            )
                        )
                    return descriptors
            except BaseException as error:
                self.fail("list", reason=type(error).__name__)
                raise

        async def read_skill(self, name):
            async def materialize(entry, binding):
                return await super(CoreSkillProvider, self).read_skill(name)

            try:
                return await registry.execute(
                    self.candidates,
                    capability_key(self.registry_entries[name])
                    if name in self.registry_entries
                    else name,
                    identity,
                    rationale,
                    materialize,
                )
            except BaseException as error:
                self.fail("read", name, type(error).__name__)
                raise

    return CoreSkillProvider

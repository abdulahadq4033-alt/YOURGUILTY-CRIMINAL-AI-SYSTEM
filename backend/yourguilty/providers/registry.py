"""Model capability registry loader for ``config/models.yaml`` (HAR-002)."""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

CapabilityFlag = Literal["yes", "no", "partial", "unknown"]


class RegistryValidationError(ValueError):
    """Raised when ``models.yaml`` / ``models.json`` cannot be parsed or validated."""


class _StrictModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class StructuredCapabilities(_StrictModel):
    """Structured output support flags verified via ``probe_providers.py``."""

    native_schema: CapabilityFlag = "unknown"
    json_mode: CapabilityFlag = "unknown"


class PricePerMTok(_StrictModel):
    """Token pricing per million tokens (``None`` when unverified)."""

    input: float | None = Field(default=None, alias="in", ge=0.0)
    output: float | None = Field(default=None, alias="out", ge=0.0)

    model_config = ConfigDict(frozen=True, extra="forbid", populate_by_name=True)


class RateLimits(_StrictModel):
    """Measured or configured provider rate limits (``None`` when unknown)."""

    rpm: int | None = Field(default=None, ge=1)
    tpm: int | None = Field(default=None, ge=1)


class ModelProfile(_StrictModel):
    """One model entry and its verified capability record."""

    id: str = Field(min_length=1, max_length=64)
    provider: str = Field(min_length=1, max_length=64)
    base_url: str | None = None
    model: str | None = None
    api_key_env: str | None = None
    context_window: int | None = Field(default=None, ge=1)
    structured: StructuredCapabilities = Field(default_factory=StructuredCapabilities)
    tools: CapabilityFlag = "unknown"
    vision: CapabilityFlag = "unknown"
    price_per_mtok: PricePerMTok = Field(default_factory=PricePerMTok)
    rate_limits: RateLimits = Field(default_factory=RateLimits)
    probe_status: str = Field(default="UNVERIFIED", min_length=1, max_length=64)

    @property
    def is_local(self) -> bool:
        """Return ``True`` when the profile runs locally without external egress."""
        return self.provider == "local"

    @property
    def is_configured(self) -> bool:
        """Return ``True`` when the profile names a concrete model ID."""
        return bool(self.model and self.model.strip())

    def supports(
        self,
        *,
        native_schema: bool = False,
        json_mode: bool = False,
        tools: bool = False,
        vision: bool = False,
    ) -> bool:
        """Return ``True`` iff every requested capability is confirmed ``"yes"``."""
        if native_schema and self.structured.native_schema != "yes":
            return False
        if json_mode and self.structured.json_mode != "yes":
            return False
        if tools and self.tools != "yes":
            return False
        if vision and self.vision != "yes":
            return False
        return True


class ModelRegistry:
    """Immutable lookup registry over validated ``ModelProfile`` entries."""

    def __init__(self, profiles: Iterable[ModelProfile], *, schema_version: str = "1.0") -> None:
        self.schema_version = schema_version
        by_id: dict[str, ModelProfile] = {}
        for profile in profiles:
            if profile.id in by_id:
                raise RegistryValidationError(f"Duplicate model profile id: '{profile.id}'")
            by_id[profile.id] = profile
        self._by_id: Mapping[str, ModelProfile] = dict(by_id)

    def get(self, profile_id: str) -> ModelProfile | None:
        return self._by_id.get(profile_id)

    def require(self, profile_id: str) -> ModelProfile:
        if profile_id not in self._by_id:
            raise KeyError(f"Unknown model profile id: {profile_id!r}")
        return self._by_id[profile_id]

    def all(self) -> tuple[ModelProfile, ...]:
        return tuple(self._by_id.values())

    def matching(
        self,
        *,
        native_schema: bool = False,
        json_mode: bool = False,
        tools: bool = False,
        vision: bool = False,
        local_only: bool = False,
    ) -> tuple[ModelProfile, ...]:
        """Return configured profiles satisfying all requested capabilities."""
        return tuple(
            profile
            for profile in self._by_id.values()
            if profile.is_configured
            and (not local_only or profile.is_local)
            and profile.supports(
                native_schema=native_schema,
                json_mode=json_mode,
                tools=tools,
                vision=vision,
            )
        )

    def __len__(self) -> int:
        return len(self._by_id)


# ------------------------------------------------------ stdlib YAML fallback


def _parse_scalar(raw: str) -> Any:
    value = raw.strip()
    if value in {"null", "Null", "NULL", "~", ""}:
        return None
    if value in {"true", "True", "TRUE"}:
        return True
    if value in {"false", "False", "FALSE"}:
        return False
    if (value.startswith('"') and value.endswith('"')) or (
        value.startswith("'") and value.endswith("'")
    ):
        return value[1:-1]
    try:
        return int(value)
    except ValueError:
        pass
    try:
        return float(value)
    except ValueError:
        return value


def _strip_comment(line: str) -> str:
    in_quote: str | None = None
    for idx, ch in enumerate(line):
        if ch in {'"', "'"}:
            if in_quote is None:
                in_quote = ch
            elif in_quote == ch:
                in_quote = None
        elif ch == "#" and in_quote is None:
            return line[:idx]
    return line


def _parse_simple_yaml(raw: str) -> dict[str, Any]:
    """Minimal indentation-based YAML parser for ``config/models.yaml`` (zero deps)."""
    lines: list[tuple[int, str]] = []
    for raw_line in raw.splitlines():
        cleaned = _strip_comment(raw_line).rstrip()
        if not cleaned.strip():
            continue
        indent = len(cleaned) - len(cleaned.lstrip(" "))
        lines.append((indent, cleaned.lstrip(" ")))

    def parse_block(index: int, expected_indent: int) -> tuple[Any, int]:
        if index >= len(lines):
            return {}, index
        if lines[index][1].startswith("- "):
            return parse_list(index, expected_indent)
        return parse_dict(index, expected_indent)

    def parse_dict(index: int, base_indent: int) -> tuple[dict[str, Any], int]:
        result: dict[str, Any] = {}
        while index < len(lines):
            indent, text = lines[index]
            if indent < base_indent or text.startswith("- "):
                break
            if indent > base_indent:
                raise RegistryValidationError(f"Unexpected indentation near '{text}'")
            if ":" not in text:
                raise RegistryValidationError(f"Expected 'key: value' near '{text}'")
            key, rest = text.split(":", 1)
            key = key.strip()
            rest = rest.strip()
            index += 1
            if rest == "":
                if index < len(lines) and lines[index][0] > indent:
                    child, index = parse_block(index, lines[index][0])
                    result[key] = child
                else:
                    result[key] = None
            else:
                result[key] = _parse_scalar(rest)
        return result, index

    def parse_list(index: int, base_indent: int) -> tuple[list[Any], int]:
        items: list[Any] = []
        while index < len(lines):
            indent, text = lines[index]
            if indent < base_indent or not text.startswith("- "):
                break
            if indent > base_indent:
                raise RegistryValidationError(f"Unexpected list indentation near '{text}'")
            entry_text = text[2:].strip()
            index += 1
            if ":" in entry_text and not (
                entry_text.startswith('"') or entry_text.startswith("'")
            ):
                key, rest = entry_text.split(":", 1)
                item: dict[str, Any] = {}
                key = key.strip()
                rest = rest.strip()
                if rest == "":
                    if index < len(lines) and lines[index][0] > indent + 2:
                        child, index = parse_block(index, lines[index][0])
                        item[key] = child
                    else:
                        item[key] = None
                else:
                    item[key] = _parse_scalar(rest)
                if index < len(lines) and lines[index][0] > indent:
                    extra, index = parse_dict(index, lines[index][0])
                    item.update(extra)
                items.append(item)
            else:
                items.append(_parse_scalar(entry_text))
        return items, index

    parsed, _ = parse_dict(0, 0)
    return parsed


def _load_raw_mapping(path: Path) -> dict[str, Any]:
    raw = path.read_text(encoding="utf-8")
    suffix = path.suffix.lower()
    if suffix == ".json":
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise RegistryValidationError(f"Malformed JSON in '{path}': {exc.msg}") from exc
    elif suffix in {".yaml", ".yml"}:
        try:
            import yaml  # type: ignore[import-untyped]

            data = yaml.safe_load(raw)
        except ImportError:
            data = _parse_simple_yaml(raw)
        except Exception as exc:
            raise RegistryValidationError(f"Malformed YAML in '{path}': {exc}") from exc
    else:
        raise RegistryValidationError(f"Unsupported registry extension '{suffix}' for '{path}'")

    if not isinstance(data, dict):
        raise RegistryValidationError(f"Registry root must be a mapping: '{path}'")
    return data


def load_model_registry(path: Path) -> ModelRegistry:
    """Load and validate a model capability registry from YAML or JSON."""
    if not path.is_file():
        raise RegistryValidationError(f"Model registry file does not exist: '{path}'")
    data = _load_raw_mapping(path)
    raw_models = data.get("models")
    if not isinstance(raw_models, list):
        raise RegistryValidationError(f"Registry '{path}' must contain a 'models' list")
    profiles: list[ModelProfile] = []
    for idx, entry in enumerate(raw_models):
        try:
            profiles.append(ModelProfile.model_validate(entry))
        except ValidationError as exc:
            raise RegistryValidationError(
                f"Invalid model entry models[{idx}] in '{path}': {exc}"
            ) from exc
    return ModelRegistry(profiles, schema_version=str(data.get("schema_version", "1.0")))


__all__ = [
    "CapabilityFlag",
    "ModelProfile",
    "ModelRegistry",
    "PricePerMTok",
    "RateLimits",
    "RegistryValidationError",
    "StructuredCapabilities",
    "load_model_registry",
]

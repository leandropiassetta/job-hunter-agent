"""Load validated local and example configuration from TOML files."""

import tomllib
from pathlib import Path

from pydantic import BaseModel

from job_hunter.config.models import BusinessRules
from job_hunter.config.profile_models import LocalProfileDocument
from job_hunter.config.source_models import SourceRegistryConfig
from job_hunter.domain.models import CandidateProfileVersion


def load_toml_model[ModelT: BaseModel](path: Path, model_type: type[ModelT]) -> ModelT:
    with path.open("rb") as source:
        data = tomllib.load(source)
    return model_type.model_validate(data)


def load_business_rules(path: Path) -> BusinessRules:
    return load_toml_model(path, BusinessRules)


def load_candidate_profile(path: Path) -> CandidateProfileVersion:
    return load_toml_model(path, CandidateProfileVersion)


def load_local_profile_document(path: Path) -> LocalProfileDocument:
    return load_toml_model(path, LocalProfileDocument)


def load_source_registry(path: Path) -> SourceRegistryConfig:
    return load_toml_model(path, SourceRegistryConfig)

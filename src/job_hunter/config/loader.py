"""Load validated local and example configuration from TOML files."""

import tomllib
from pathlib import Path

from pydantic import BaseModel

from job_hunter.config.feed_models import FeedWorkerConfig
from job_hunter.config.greenhouse_models import GreenhouseSourceConfig
from job_hunter.config.manual_job_models import LocalManualJobDocument
from job_hunter.config.matching_operations_models import MatchingOperationsConfig
from job_hunter.config.models import BusinessRules
from job_hunter.config.profile_models import LocalProfileDocument
from job_hunter.config.source_models import SourceRegistryConfig
from job_hunter.domain.models import CandidateProfileVersion


def load_toml_model[ModelT: BaseModel](path: Path, model_type: type[ModelT]) -> ModelT:
    with path.open("rb") as source:
        data = tomllib.load(source)
    return model_type.model_validate(data)


def parse_toml_model[ModelT: BaseModel](
    data: bytes,
    model_type: type[ModelT],
) -> ModelT:
    return model_type.model_validate(tomllib.loads(data.decode("utf-8")))


def load_business_rules(path: Path) -> BusinessRules:
    return load_toml_model(path, BusinessRules)


def load_candidate_profile(path: Path) -> CandidateProfileVersion:
    return load_toml_model(path, CandidateProfileVersion)


def load_local_profile_document(path: Path) -> LocalProfileDocument:
    return load_toml_model(path, LocalProfileDocument)


def parse_local_profile_document(data: bytes) -> LocalProfileDocument:
    return parse_toml_model(data, LocalProfileDocument)


def load_local_manual_job_document(path: Path) -> LocalManualJobDocument:
    return load_toml_model(path, LocalManualJobDocument)


def parse_local_manual_job_document(data: bytes) -> LocalManualJobDocument:
    return parse_toml_model(data, LocalManualJobDocument)


def load_source_registry(path: Path) -> SourceRegistryConfig:
    return load_toml_model(path, SourceRegistryConfig)


def load_greenhouse_source(path: Path) -> GreenhouseSourceConfig:
    return load_toml_model(path, GreenhouseSourceConfig)


def load_matching_operations(path: Path) -> MatchingOperationsConfig:
    return load_toml_model(path, MatchingOperationsConfig)


def load_feed_worker_config(path: Path) -> FeedWorkerConfig:
    return load_toml_model(path, FeedWorkerConfig)

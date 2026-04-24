import os
from pathlib import Path

import yaml


class Config:
    def __init__(self):
        self.namespace_prefix = os.getenv("NAMESPACE_PREFIX", "wksp-user")
        self.cache_ttl_seconds = int(os.getenv("CACHE_TTL_SECONDS", "30"))
        self.refresh_interval_seconds = int(os.getenv("REFRESH_INTERVAL_SECONDS", "30"))
        self.modules_config_path = os.getenv("MODULES_CONFIG_PATH", "/config/modules.yaml")
        self.in_cluster = os.getenv("IN_CLUSTER", "true").lower() == "true"
        self.modules = self._load_modules()

    def _load_modules(self) -> list[dict]:
        path = Path(self.modules_config_path)
        if path.exists():
            with open(path) as f:
                data = yaml.safe_load(f)
            return data.get("modules", [])
        return self._default_modules()

    def _default_modules(self) -> list[dict]:
        return [
            {
                "module": 3,
                "name": "Parksmap Deployment",
                "checks": [
                    {"type": "deployment_exists", "params": {"name": "parksmap", "min_replicas": 1}},
                ],
            },
            {
                "module": 4,
                "name": "Scaling",
                "checks": [
                    {"type": "deployment_exists", "params": {"name": "parksmap", "min_replicas": 2}},
                ],
            },
            {
                "module": 5,
                "name": "Routes",
                "checks": [
                    {"type": "route_exists", "params": {"name": "parksmap"}},
                ],
            },
            {
                "module": 7,
                "name": "Permissions (RBAC)",
                "checks": [
                    {"type": "rolebinding_view_default", "params": {}},
                ],
            },
            {
                "module": 9,
                "name": "Nationalparks Backend",
                "checks": [
                    {"type": "deployment_exists", "params": {"name": "nationalparks", "min_replicas": 1}},
                    {"type": "buildconfig_exists", "params": {"name_substring": "nationalparks"}},
                    {"type": "route_exists", "params": {"name": "nationalparks", "required_labels": {"type": "parksmap-backend"}}},
                ],
            },
            {
                "module": 10,
                "name": "Database",
                "checks": [
                    {"type": "deployment_exists", "params": {"name": "mongodb", "min_replicas": 1}},
                    {"type": "secret_exists", "params": {"name_pattern": "mongodb.*"}},
                    {"type": "service_exists", "params": {"name": "mongodb"}},
                ],
            },
            {
                "module": 11,
                "name": "Health Checks",
                "checks": [
                    {"type": "deployment_has_probes", "params": {"name": "nationalparks"}},
                ],
            },
            {
                "module": 12,
                "name": "Pipelines",
                "checks": [
                    {"type": "pipeline_exists", "params": {}},
                    {"type": "pipelinerun_succeeded", "params": {}},
                    {"type": "task_exists", "params": {}},
                ],
            },
            {
                "module": 13,
                "name": "Triggers",
                "checks": [
                    {"type": "resource_exists", "params": {"group": "triggers.tekton.dev", "version": "v1beta1", "plural": "triggertemplates"}},
                    {"type": "resource_exists", "params": {"group": "triggers.tekton.dev", "version": "v1beta1", "plural": "triggerbindings"}},
                    {"type": "resource_exists", "params": {"group": "triggers.tekton.dev", "version": "v1beta1", "plural": "eventlisteners"}},
                ],
            },
        ]


config = Config()

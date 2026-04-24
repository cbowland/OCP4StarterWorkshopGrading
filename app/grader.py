import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

from app.checks import CHECK_REGISTRY
from app.config import Config
from app.k8s_client import K8sClient
from app.models import (
    CheckResult,
    GradingResponse,
    ModuleResult,
    ModuleSummary,
    SummaryStats,
    UserResult,
)

logger = logging.getLogger(__name__)


class Grader:
    def __init__(self, config: Config, k8s: K8sClient):
        self.config = config
        self.k8s = k8s
        self._cache: GradingResponse | None = None
        self._cache_time: float = 0

    def get_grades(self) -> GradingResponse:
        now = time.time()
        if self._cache and (now - self._cache_time) < self.config.cache_ttl_seconds:
            self._cache.cache_age_seconds = int(now - self._cache_time)
            return self._cache

        result = self._compute_grades()
        self._cache = result
        self._cache_time = now
        return result

    def get_user_grades(self, username: str) -> UserResult | None:
        grades = self.get_grades()
        for user in grades.users:
            if user.username == username:
                return user
        return None

    def _compute_grades(self) -> GradingResponse:
        namespaces = self.k8s.list_namespaces(self.config.namespace_prefix)
        logger.info("Found %d user namespaces", len(namespaces))

        user_results = []
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = {
                executor.submit(self._grade_namespace, ns): ns
                for ns in namespaces
            }
            for future in as_completed(futures):
                ns = futures[future]
                try:
                    user_results.append(future.result())
                except Exception:
                    logger.exception("Failed to grade namespace %s", ns)

        user_results.sort(key=lambda u: (-u.completion_pct, u.username))

        modules_summary = self._compute_summary(user_results)
        total_users = len(user_results)
        avg_pct = sum(u.completion_pct for u in user_results) / total_users if total_users else 0

        return GradingResponse(
            timestamp=datetime.now(timezone.utc).isoformat(),
            cache_age_seconds=0,
            summary=SummaryStats(
                total_users=total_users,
                average_completion_pct=round(avg_pct, 1),
                modules_summary=modules_summary,
            ),
            users=user_results,
        )

    def _grade_namespace(self, namespace: str) -> UserResult:
        username = namespace.removeprefix(self.config.namespace_prefix)
        if not username:
            username = namespace

        resources = self._fetch_resources(namespace)
        module_results = []
        total_passed = 0
        total_checks = 0

        for module_def in self.config.modules:
            checks = []
            for check_def in module_def["checks"]:
                check_type = check_def["type"]
                params = dict(check_def.get("params", {}))

                check_fn = CHECK_REGISTRY.get(check_type)
                if not check_fn:
                    checks.append(CheckResult(
                        description=f"Unknown check type: {check_type}",
                        passed=False,
                        details="Check type not registered",
                    ))
                    total_checks += 1
                    continue

                resource_data = self._get_resource_for_check(check_type, params, resources, namespace)
                result = check_fn(**resource_data, **params)
                checks.append(result)
                total_checks += 1
                if result.passed:
                    total_passed += 1

            all_passed = all(c.passed for c in checks)
            module_results.append(ModuleResult(
                module=module_def["module"],
                name=module_def["name"],
                passed=all_passed,
                checks=checks,
            ))

        pct = round((total_passed / total_checks) * 100, 1) if total_checks else 0

        return UserResult(
            username=username,
            namespace=namespace,
            completion_pct=pct,
            total_checks_passed=total_passed,
            total_checks=total_checks,
            modules=module_results,
        )

    def _fetch_resources(self, namespace: str) -> dict:
        return {
            "deployments": self.k8s.get_deployments(namespace),
            "services": self.k8s.get_services(namespace),
            "secrets": self.k8s.get_secrets(namespace),
            "rolebindings": self.k8s.get_rolebindings(namespace),
            "routes": self.k8s.get_routes(namespace),
            "buildconfigs": self.k8s.get_buildconfigs(namespace),
            "pipelines": self.k8s.get_pipelines(namespace),
            "pipelineruns": self.k8s.get_pipelineruns(namespace),
            "tasks": self.k8s.get_tasks(namespace),
        }

    def _get_resource_for_check(self, check_type: str, params: dict, resources: dict, namespace: str) -> dict:
        mapping = {
            "deployment_exists": {"deployments": resources["deployments"]},
            "deployment_has_probes": {"deployments": resources["deployments"]},
            "route_exists": {"routes": resources["routes"]},
            "rolebinding_view_default": {"rolebindings": resources["rolebindings"], "namespace": namespace},
            "secret_exists": {"secrets": resources["secrets"]},
            "service_exists": {"services": resources["services"]},
            "buildconfig_exists": {"buildconfigs": resources["buildconfigs"]},
            "pipeline_exists": {"pipelines": resources["pipelines"]},
            "pipelinerun_succeeded": {"pipelineruns": resources["pipelineruns"]},
            "task_exists": {"tasks": resources["tasks"]},
            "resource_exists": {
                "resources": self.k8s.get_custom_resources(
                    params.get("group", ""),
                    params.get("version", ""),
                    namespace,
                    params.get("plural", ""),
                )
            },
        }
        return mapping.get(check_type, {})

    def _compute_summary(self, user_results: list[UserResult]) -> list[ModuleSummary]:
        summary = []
        for module_def in self.config.modules:
            mod_num = module_def["module"]
            completed = sum(
                1 for u in user_results
                for m in u.modules
                if m.module == mod_num and m.passed
            )
            summary.append(ModuleSummary(
                module=mod_num,
                name=module_def["name"],
                completed_count=completed,
            ))
        return summary

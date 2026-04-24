import re

from app.models import CheckResult


def check_deployment_exists(deployments: list, name: str, min_replicas: int = 1, **_) -> CheckResult:
    for dep in deployments:
        dep_name = dep.metadata.name if hasattr(dep, "metadata") else ""
        if dep_name == name:
            available = dep.status.available_replicas or 0 if hasattr(dep, "status") and dep.status else 0
            if available >= min_replicas:
                return CheckResult(
                    description=f"Deployment '{name}' exists with >= {min_replicas} replica(s)",
                    passed=True,
                    details=f"{available} replica(s) available",
                )
            return CheckResult(
                description=f"Deployment '{name}' exists with >= {min_replicas} replica(s)",
                passed=False,
                details=f"Found but only {available} replica(s) available (need {min_replicas})",
            )
    return CheckResult(
        description=f"Deployment '{name}' exists with >= {min_replicas} replica(s)",
        passed=False,
        details="Deployment not found",
    )


def check_route_exists(routes: list, name: str, required_labels: dict | None = None, **_) -> CheckResult:
    for route in routes:
        route_name = route.get("metadata", {}).get("name", "") if isinstance(route, dict) else ""
        if route_name == name:
            if required_labels:
                labels = route.get("metadata", {}).get("labels", {}) or {}
                missing = {k: v for k, v in required_labels.items() if labels.get(k) != v}
                if missing:
                    return CheckResult(
                        description=f"Route '{name}' with labels {required_labels}",
                        passed=False,
                        details=f"Route exists but missing labels: {missing}",
                    )
            label_info = f" with labels {required_labels}" if required_labels else ""
            return CheckResult(
                description=f"Route '{name}'{label_info}",
                passed=True,
                details="Route found",
            )
    label_info = f" with labels {required_labels}" if required_labels else ""
    return CheckResult(
        description=f"Route '{name}'{label_info}",
        passed=False,
        details="Route not found",
    )


def check_rolebinding_view_default(rolebindings: list, namespace: str = "", **_) -> CheckResult:
    sa_name = f"system:serviceaccount:{namespace}:default"
    for rb in rolebindings:
        role_ref = rb.role_ref
        if role_ref.kind == "ClusterRole" and role_ref.name == "view":
            for subject in rb.subjects or []:
                if subject.kind == "ServiceAccount" and subject.name == "default":
                    return CheckResult(
                        description="RoleBinding granting 'view' to default SA",
                        passed=True,
                        details=f"RoleBinding '{rb.metadata.name}' grants view to default SA",
                    )
    return CheckResult(
        description="RoleBinding granting 'view' to default SA",
        passed=False,
        details="No RoleBinding found granting 'view' ClusterRole to default ServiceAccount",
    )


def check_secret_exists(secrets: list, name_pattern: str, **_) -> CheckResult:
    pattern = re.compile(name_pattern)
    for secret in secrets:
        if pattern.match(secret.metadata.name):
            return CheckResult(
                description=f"Secret matching '{name_pattern}'",
                passed=True,
                details=f"Found secret '{secret.metadata.name}'",
            )
    return CheckResult(
        description=f"Secret matching '{name_pattern}'",
        passed=False,
        details="No matching secret found",
    )


def check_service_exists(services: list, name: str, **_) -> CheckResult:
    for svc in services:
        if svc.metadata.name == name:
            return CheckResult(
                description=f"Service '{name}' exists",
                passed=True,
                details="Service found",
            )
    return CheckResult(
        description=f"Service '{name}' exists",
        passed=False,
        details="Service not found",
    )


def check_deployment_has_probes(deployments: list, name: str, **_) -> CheckResult:
    for dep in deployments:
        if dep.metadata.name == name:
            containers = dep.spec.template.spec.containers if dep.spec and dep.spec.template else []
            for container in containers:
                has_readiness = container.readiness_probe is not None
                has_liveness = container.liveness_probe is not None
                if has_readiness and has_liveness:
                    return CheckResult(
                        description=f"Deployment '{name}' has health probes",
                        passed=True,
                        details="Both readiness and liveness probes configured",
                    )
                missing = []
                if not has_readiness:
                    missing.append("readiness")
                if not has_liveness:
                    missing.append("liveness")
                return CheckResult(
                    description=f"Deployment '{name}' has health probes",
                    passed=False,
                    details=f"Missing probe(s): {', '.join(missing)}",
                )
            return CheckResult(
                description=f"Deployment '{name}' has health probes",
                passed=False,
                details="No containers found in deployment spec",
            )
    return CheckResult(
        description=f"Deployment '{name}' has health probes",
        passed=False,
        details="Deployment not found",
    )


def check_buildconfig_exists(buildconfigs: list, name_substring: str, **_) -> CheckResult:
    for bc in buildconfigs:
        bc_name = bc.get("metadata", {}).get("name", "") if isinstance(bc, dict) else ""
        if name_substring in bc_name:
            return CheckResult(
                description=f"BuildConfig containing '{name_substring}'",
                passed=True,
                details=f"Found BuildConfig '{bc_name}'",
            )
    return CheckResult(
        description=f"BuildConfig containing '{name_substring}'",
        passed=False,
        details="No matching BuildConfig found",
    )


def check_pipeline_exists(pipelines: list, **_) -> CheckResult:
    if pipelines:
        names = [p.get("metadata", {}).get("name", "?") for p in pipelines]
        return CheckResult(
            description="Pipeline exists",
            passed=True,
            details=f"Found pipeline(s): {', '.join(names)}",
        )
    return CheckResult(
        description="Pipeline exists",
        passed=False,
        details="No Pipeline resources found",
    )


def check_pipelinerun_succeeded(pipelineruns: list, **_) -> CheckResult:
    for pr in pipelineruns:
        conditions = pr.get("status", {}).get("conditions", []) if isinstance(pr, dict) else []
        for cond in conditions:
            if cond.get("type") == "Succeeded" and cond.get("status") == "True":
                name = pr.get("metadata", {}).get("name", "?")
                return CheckResult(
                    description="PipelineRun succeeded",
                    passed=True,
                    details=f"PipelineRun '{name}' completed successfully",
                )
    if pipelineruns:
        return CheckResult(
            description="PipelineRun succeeded",
            passed=False,
            details=f"Found {len(pipelineruns)} PipelineRun(s) but none succeeded",
        )
    return CheckResult(
        description="PipelineRun succeeded",
        passed=False,
        details="No PipelineRun resources found",
    )


def check_task_exists(tasks: list, **_) -> CheckResult:
    if tasks:
        names = [t.get("metadata", {}).get("name", "?") for t in tasks]
        return CheckResult(
            description="Task exists",
            passed=True,
            details=f"Found task(s): {', '.join(names)}",
        )
    return CheckResult(
        description="Task exists",
        passed=False,
        details="No Task resources found",
    )


def check_resource_exists(resources: list, group: str = "", version: str = "", plural: str = "", **_) -> CheckResult:
    label = plural.rstrip("s").replace("trigger", "Trigger").replace("template", "Template").replace("binding", "Binding").replace("eventlistener", "EventListener")
    if resources:
        names = [r.get("metadata", {}).get("name", "?") for r in resources]
        return CheckResult(
            description=f"{plural} exists",
            passed=True,
            details=f"Found: {', '.join(names)}",
        )
    return CheckResult(
        description=f"{plural} exists",
        passed=False,
        details=f"No {plural} found",
    )


CHECK_REGISTRY: dict[str, callable] = {
    "deployment_exists": check_deployment_exists,
    "deployment_has_probes": check_deployment_has_probes,
    "route_exists": check_route_exists,
    "rolebinding_view_default": check_rolebinding_view_default,
    "secret_exists": check_secret_exists,
    "service_exists": check_service_exists,
    "buildconfig_exists": check_buildconfig_exists,
    "pipeline_exists": check_pipeline_exists,
    "pipelinerun_succeeded": check_pipelinerun_succeeded,
    "task_exists": check_task_exists,
    "resource_exists": check_resource_exists,
}

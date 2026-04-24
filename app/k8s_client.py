import logging

from kubernetes import client, config as k8s_config
from kubernetes.client.exceptions import ApiException

logger = logging.getLogger(__name__)


class K8sClient:
    def __init__(self, in_cluster: bool = True):
        if in_cluster:
            k8s_config.load_incluster_config()
        else:
            k8s_config.load_kube_config()

        self.core_v1 = client.CoreV1Api()
        self.apps_v1 = client.AppsV1Api()
        self.rbac_v1 = client.RbacAuthorizationV1Api()
        self.custom = client.CustomObjectsApi()

    def list_namespaces(self, prefix: str) -> list[str]:
        ns_list = self.core_v1.list_namespace()
        return sorted(
            ns.metadata.name
            for ns in ns_list.items
            if ns.metadata.name.startswith(prefix)
        )

    def get_deployments(self, namespace: str) -> list:
        return self.apps_v1.list_namespaced_deployment(namespace).items

    def get_services(self, namespace: str) -> list:
        return self.core_v1.list_namespaced_service(namespace).items

    def get_secrets(self, namespace: str) -> list:
        return self.core_v1.list_namespaced_secret(namespace).items

    def get_rolebindings(self, namespace: str) -> list:
        return self.rbac_v1.list_namespaced_role_binding(namespace).items

    def get_routes(self, namespace: str) -> list:
        return self._list_custom("route.openshift.io", "v1", namespace, "routes")

    def get_buildconfigs(self, namespace: str) -> list:
        return self._list_custom("build.openshift.io", "v1", namespace, "buildconfigs")

    def get_pipelines(self, namespace: str) -> list:
        return self._list_custom("tekton.dev", "v1", namespace, "pipelines")

    def get_pipelineruns(self, namespace: str) -> list:
        return self._list_custom("tekton.dev", "v1", namespace, "pipelineruns")

    def get_tasks(self, namespace: str) -> list:
        return self._list_custom("tekton.dev", "v1", namespace, "tasks")

    def get_custom_resources(self, group: str, version: str, namespace: str, plural: str) -> list:
        return self._list_custom(group, version, namespace, plural)

    def _list_custom(self, group: str, version: str, namespace: str, plural: str) -> list:
        try:
            result = self.custom.list_namespaced_custom_object(group, version, namespace, plural)
            return result.get("items", [])
        except ApiException as e:
            if e.status == 404:
                logger.debug("CRD %s/%s/%s not found on cluster", group, version, plural)
                return []
            raise

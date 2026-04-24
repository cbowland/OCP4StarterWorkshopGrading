from pydantic import BaseModel


class CheckResult(BaseModel):
    description: str
    passed: bool
    details: str


class ModuleResult(BaseModel):
    module: int
    name: str
    passed: bool
    checks: list[CheckResult]


class UserResult(BaseModel):
    username: str
    namespace: str
    completion_pct: float
    total_checks_passed: int
    total_checks: int
    modules: list[ModuleResult]


class ModuleSummary(BaseModel):
    module: int
    name: str
    completed_count: int


class SummaryStats(BaseModel):
    total_users: int
    average_completion_pct: float
    modules_summary: list[ModuleSummary]


class GradingResponse(BaseModel):
    timestamp: str
    cache_age_seconds: int
    summary: SummaryStats
    users: list[UserResult]


class ConfigResponse(BaseModel):
    modules: list[dict]
    refresh_interval_seconds: int

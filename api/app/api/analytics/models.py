from pydantic import BaseModel


class DailyCount(BaseModel):
    date: str
    count: int


class EmployeeSummary(BaseModel):
    employee_id: str
    employee_email: str
    total: int


class AnalyticsSummaryResponse(BaseModel):
    total_closed: int
    avg_per_day: float
    tickets_by_day: list[DailyCount]
    employees: list[EmployeeSummary]


class EmployeeDetailResponse(BaseModel):
    employee_id: str
    employee_email: str
    total: int
    tickets_by_day: list[DailyCount]

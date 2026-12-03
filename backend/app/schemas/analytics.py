from datetime import date as date_type

from pydantic import BaseModel

class DailyStats(BaseModel):
    date: date_type
    booked: int
    completed: int
    no_show: int
    capacity: int
    occupancy_pct: float
    avg_wait_minutes: float | None

class AnalyticsSummary(BaseModel):
    days: list[DailyStats]
    no_show_rate_pct: float
    avg_wait_minutes: float | None
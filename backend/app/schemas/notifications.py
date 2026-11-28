from datetime import datetime

from pydantic import BaseModel


class StudentNotificationItem(BaseModel):
    id: str
    type: str
    title: str
    message: str
    link: str
    is_read: bool
    announcement_id: str | None = None
    created_at: datetime


class PaginatedNotificationsData(BaseModel):
    items: list[StudentNotificationItem]
    unread_count: int
    total: int
    page: int
    page_size: int
    total_pages: int


class StudentPointTransactionItem(BaseModel):
    id: str
    transaction_type: str
    points: int
    description: str
    competition_day: int | None = None
    scoring_config_version: int
    related_submission_id: str | None = None
    created_at: datetime


class PaginatedPointTransactionsData(BaseModel):
    items: list[StudentPointTransactionItem]
    total: int
    page: int
    page_size: int
    total_pages: int


class StudentActivityItem(BaseModel):
    id: str
    type: str
    title: str
    detail: str
    points: int
    created_at: datetime

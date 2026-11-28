from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class LeaderboardEntryItem(BaseModel):
    rank: int
    student_id: str
    name: str
    reg_no: str
    college: str
    department: str
    year: str
    leetcode_username: str | None = None
    avatar_color: str
    account_status: Literal["active", "suspended"]
    total_points: int
    difficulty_points: int
    time_bonus_points: int
    daily_login_points: int
    streak_bonus_points: int
    completion_bonus_points: int
    adjustment_points: int
    solved_count: int
    current_streak: int
    longest_streak: int
    earliest_accepted_at: datetime | None = None
    is_current_user: bool = False


class PaginatedLeaderboardData(BaseModel):
    items: list[LeaderboardEntryItem]
    total: int
    page: int
    page_size: int
    total_pages: int
    leaderboard_frozen: bool
    tie_breaking_policy: str
    current_user_entry: LeaderboardEntryItem | None = None
    pending_submissions_count: int | None = None


class AdminFreezeLeaderboardRequest(BaseModel):
    confirm_with_pending: bool = False
    reason: str | None = None

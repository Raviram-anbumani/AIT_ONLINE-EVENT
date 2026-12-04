"""Central model registry so Base.metadata discovers every SQLAlchemy table."""

from app.models.achievement import AchievementDefinition, StudentAchievement
from app.models.admin import Admin
from app.models.announcement import Announcement
from app.models.audit_log import AuditLog
from app.models.auth_session import AuthSession
from app.models.challenge import Challenge
from app.models.coding_session import CodingSession, CodingSessionEvent
from app.models.competition import CompetitionSettings
from app.models.daily_login import DailyLogin
from app.models.excel_import_batch import ExcelImportBatch
from app.models.leaderboard_snapshot import LeaderboardSnapshot
from app.models.notification import Notification
from app.models.point_adjustment import PointAdjustment
from app.models.point_transaction import PointTransaction
from app.models.scoring_config import ScoringConfig
from app.models.streak_milestone import StreakMilestoneAward
from app.models.student import Student
from app.models.student_activity import StudentActivity
from app.models.submission import Submission

__all__ = [
    "AchievementDefinition",
    "Admin",
    "Announcement",
    "AuditLog",
    "AuthSession",
    "Challenge",
    "CodingSession",
    "CodingSessionEvent",
    "CompetitionSettings",
    "DailyLogin",
    "ExcelImportBatch",
    "LeaderboardSnapshot",
    "Notification",
    "PointAdjustment",
    "PointTransaction",
    "ScoringConfig",
    "StreakMilestoneAward",
    "Student",
    "StudentAchievement",
    "StudentActivity",
    "Submission",
]

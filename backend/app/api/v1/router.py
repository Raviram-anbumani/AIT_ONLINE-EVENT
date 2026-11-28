from fastapi import APIRouter

from app.api.v1.endpoints.admin_announcements import router as admin_announcements_router
from app.api.v1.endpoints.admin_audit_logs import router as admin_audit_logs_router
from app.api.v1.endpoints.admin_challenges import router as admin_challenges_router
from app.api.v1.endpoints.admin_dashboard import router as admin_dashboard_router
from app.api.v1.endpoints.admin_dev_clock import router as admin_dev_clock_router
from app.api.v1.endpoints.admin_leaderboard import router as admin_leaderboard_router
from app.api.v1.endpoints.admin_point_adjustments import (
    router as admin_point_adjustments_router,
)
from app.api.v1.endpoints.admin_scoring import router as admin_scoring_router
from app.api.v1.endpoints.admin_settings import router as admin_settings_router
from app.api.v1.endpoints.admin_students import router as admin_students_router
from app.api.v1.endpoints.admin_submissions import router as admin_submissions_router
from app.api.v1.endpoints.auth_admin import router as auth_admin_router
from app.api.v1.endpoints.auth_student import router as auth_student_router
from app.api.v1.endpoints.student_competition import router as student_competition_router
from app.api.v1.endpoints.student_leaderboard import router as student_leaderboard_router
from app.api.v1.endpoints.student_notifications import (
    router as student_notifications_router,
)
from app.api.v1.endpoints.student_submissions import router as student_submissions_router

api_v1_router = APIRouter()
api_v1_router.include_router(auth_student_router)
api_v1_router.include_router(auth_admin_router)
api_v1_router.include_router(student_competition_router)
api_v1_router.include_router(student_submissions_router)
api_v1_router.include_router(student_leaderboard_router)
api_v1_router.include_router(student_notifications_router)
api_v1_router.include_router(admin_submissions_router)
api_v1_router.include_router(admin_challenges_router)
api_v1_router.include_router(admin_students_router)
api_v1_router.include_router(admin_announcements_router)
api_v1_router.include_router(admin_scoring_router)
api_v1_router.include_router(admin_point_adjustments_router)
api_v1_router.include_router(admin_audit_logs_router)
api_v1_router.include_router(admin_dashboard_router)
api_v1_router.include_router(admin_leaderboard_router)
api_v1_router.include_router(admin_settings_router)
api_v1_router.include_router(admin_dev_clock_router)

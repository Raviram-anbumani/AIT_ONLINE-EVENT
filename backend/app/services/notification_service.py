from datetime import datetime
import math

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.time_ist import ensure_utc
from app.models.achievement import StudentAchievement
from app.models.notification import Notification
from app.models.point_transaction import PointTransaction
from app.models.student_activity import StudentActivity
from app.schemas.notifications import (
    PaginatedNotificationsData,
    PaginatedPointTransactionsData,
    StudentActivityItem,
    StudentNotificationItem,
    StudentPointTransactionItem,
)


def create_student_notification(
    db: Session,
    *,
    student_id: str,
    notif_type: str,
    title: str,
    message: str,
    link: str = "/dashboard",
    created_at_utc: datetime | None = None,
) -> Notification:
    notif = Notification(
        student_id=student_id,
        type=notif_type,
        title=title[:255],
        message=message,
        link=link,
        is_read=False,
        is_demo=False,
        created_at=ensure_utc(created_at_utc) if created_at_utc else ensure_utc(datetime.utcnow()),
    )
    db.add(notif)
    return notif


def create_student_activity(
    db: Session,
    *,
    student_id: str,
    activity_type: str,
    title: str,
    detail: str,
    points: int = 0,
    created_at_utc: datetime | None = None,
) -> StudentActivity:
    act = StudentActivity(
        student_id=student_id,
        type=activity_type,
        title=title[:255],
        detail=detail[:500],
        points=points,
        is_demo=False,
        created_at=ensure_utc(created_at_utc) if created_at_utc else ensure_utc(datetime.utcnow()),
    )
    db.add(act)
    return act


def list_student_notifications(
    db: Session,
    *,
    student_id: str,
    page: int = 1,
    page_size: int = 30,
) -> PaginatedNotificationsData:
    total = int(
        db.scalar(
            select(func.count(Notification.id)).where(Notification.student_id == student_id)
        )
        or 0
    )
    unread_count = int(
        db.scalar(
            select(func.count(Notification.id)).where(
                Notification.student_id == student_id,
                Notification.is_read.is_(False),
            )
        )
        or 0
    )
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    offset = (page - 1) * page_size

    rows = list(
        db.scalars(
            select(Notification)
            .where(Notification.student_id == student_id)
            .order_by(Notification.created_at.desc())
            .offset(offset)
            .limit(page_size)
        ).all()
    )
    return PaginatedNotificationsData(
        items=[
            StudentNotificationItem(
                id=row.id,
                type=row.type,
                title=row.title,
                message=row.message,
                link=row.link,
                is_read=row.is_read,
                announcement_id=row.announcement_id,
                created_at=ensure_utc(row.created_at),
            )
            for row in rows
        ],
        unread_count=unread_count,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def mark_student_notification_read(
    db: Session,
    *,
    student_id: str,
    notification_id: str,
) -> StudentNotificationItem:
    notif = db.scalar(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.student_id == student_id,
        )
    )
    if notif is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found.",
        )
    if not notif.is_read:
        notif.is_read = True
        db.commit()
        db.refresh(notif)
    return StudentNotificationItem(
        id=notif.id,
        type=notif.type,
        title=notif.title,
        message=notif.message,
        link=notif.link,
        is_read=notif.is_read,
        announcement_id=notif.announcement_id,
        created_at=ensure_utc(notif.created_at),
    )


def mark_all_student_notifications_read(db: Session, *, student_id: str) -> int:
    res = db.execute(
        update(Notification)
        .where(
            Notification.student_id == student_id,
            Notification.is_read.is_(False),
        )
        .values(is_read=True)
    )
    db.commit()
    return int(res.rowcount or 0)


def list_student_point_transactions(
    db: Session,
    *,
    student_id: str,
    page: int = 1,
    page_size: int = 25,
) -> PaginatedPointTransactionsData:
    total = int(
        db.scalar(
            select(func.count(PointTransaction.id)).where(
                PointTransaction.student_id == student_id
            )
        )
        or 0
    )
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    offset = (page - 1) * page_size

    rows = list(
        db.scalars(
            select(PointTransaction)
            .where(PointTransaction.student_id == student_id)
            .order_by(PointTransaction.created_at.desc(), PointTransaction.id.desc())
            .offset(offset)
            .limit(page_size)
        ).all()
    )
    return PaginatedPointTransactionsData(
        items=[
            StudentPointTransactionItem(
                id=row.id,
                transaction_type=row.transaction_type,
                points=row.points,
                description=row.description,
                competition_day=row.competition_day,
                scoring_config_version=row.scoring_config_version,
                related_submission_id=row.related_submission_id,
                created_at=ensure_utc(row.created_at),
            )
            for row in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def list_student_activities(
    db: Session,
    *,
    student_id: str,
    limit: int = 20,
) -> list[StudentActivityItem]:
    rows = list(
        db.scalars(
            select(StudentActivity)
            .where(StudentActivity.student_id == student_id)
            .order_by(StudentActivity.created_at.desc())
            .limit(limit)
        ).all()
    )
    return [
        StudentActivityItem(
            id=row.id,
            type=row.type,
            title=row.title,
            detail=row.detail,
            points=row.points,
            created_at=ensure_utc(row.created_at),
        )
        for row in rows
    ]


def mark_student_achievements_seen(db: Session, *, student_id: str) -> int:
    res = db.execute(
        update(StudentAchievement)
        .where(
            StudentAchievement.student_id == student_id,
            StudentAchievement.seen.is_(False),
        )
        .values(seen=True)
    )
    db.commit()
    return int(res.rowcount or 0)

from datetime import datetime
import math

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.rbac import AdminRole
from app.core.time_ist import ensure_utc
from app.models.admin import Admin
from app.models.announcement import Announcement
from app.models.audit_log import AuditLog
from app.models.notification import Notification
from app.models.student import Student
from app.schemas.admin_management import (
    AdminAnnouncementCreateRequest,
    AdminAnnouncementItem,
    AdminAnnouncementUpdateRequest,
    PaginatedAdminAnnouncementsData,
)


def _role_label(role: str) -> str:
    return "Super Admin" if role == AdminRole.SUPER_ADMIN.value else "Club Admin"


def _to_admin_announcement_item(ann: Announcement) -> AdminAnnouncementItem:
    return AdminAnnouncementItem(
        id=ann.id,
        title=ann.title,
        message=ann.message,
        type=ann.type,
        status=ann.status,  # type: ignore[arg-type]
        scheduled_for=(
            ensure_utc(ann.scheduled_for) if ann.scheduled_for else None
        ),
        published_at=ensure_utc(ann.published_at) if ann.published_at else None,
        archived_at=ensure_utc(ann.archived_at) if ann.archived_at else None,
        created_by_admin_id=ann.created_by_admin_id,
        updated_by_admin_id=ann.updated_by_admin_id,
        created_at=ensure_utc(ann.created_at),
        updated_at=ensure_utc(ann.updated_at),
    )


def list_admin_announcements(
    db: Session,
    *,
    announcement_status: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> PaginatedAdminAnnouncementsData:
    stmt = select(Announcement)
    count_stmt = select(func.count(Announcement.id))

    if announcement_status is not None:
        stmt = stmt.where(Announcement.status == announcement_status)
        count_stmt = count_stmt.where(Announcement.status == announcement_status)

    total = int(db.scalar(count_stmt) or 0)
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    offset = (page - 1) * page_size

    rows = list(
        db.scalars(
            stmt.order_by(Announcement.created_at.desc())
            .offset(offset)
            .limit(page_size)
        ).all()
    )
    return PaginatedAdminAnnouncementsData(
        items=[_to_admin_announcement_item(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def get_admin_announcement_detail(
    db: Session, *, announcement_id: str
) -> AdminAnnouncementItem:
    ann = db.get(Announcement, announcement_id)
    if ann is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Announcement not found.",
        )
    return _to_admin_announcement_item(ann)


def create_admin_announcement(
    db: Session,
    *,
    admin: Admin,
    payload: AdminAnnouncementCreateRequest,
    now_utc: datetime,
) -> AdminAnnouncementItem:
    authoritative_utc = ensure_utc(now_utc)
    ann = Announcement(
        title=payload.title,
        message=payload.message,
        type=payload.type,
        status="draft",
        scheduled_for=(
            ensure_utc(payload.scheduled_for) if payload.scheduled_for else None
        ),
        published_at=None,
        archived_at=None,
        created_by_admin_id=admin.id,
        updated_by_admin_id=admin.id,
        is_demo=False,
        created_at=authoritative_utc,
        updated_at=authoritative_utc,
    )
    db.add(ann)
    db.flush()

    db.add(
        AuditLog(
            admin_id=admin.id,
            admin_name=admin.name,
            admin_role=_role_label(admin.role),
            action="ANNOUNCEMENT_CREATED",
            module="Announcements",
            affected_record=ann.title,
            description=f"{admin.name} created draft announcement '{ann.title}'.",
        )
    )
    db.commit()
    db.refresh(ann)
    return _to_admin_announcement_item(ann)


def update_admin_announcement(
    db: Session,
    *,
    announcement_id: str,
    admin: Admin,
    payload: AdminAnnouncementUpdateRequest,
    now_utc: datetime,
) -> AdminAnnouncementItem:
    ann = db.scalar(
        select(Announcement).where(Announcement.id == announcement_id).with_for_update()
    )
    if ann is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Announcement not found.",
        )

    if ann.status == "archived":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Archived announcements cannot be edited.",
        )

    if payload.title is not None:
        ann.title = payload.title
    if payload.message is not None:
        ann.message = payload.message
    if payload.type is not None:
        ann.type = payload.type
    if payload.scheduled_for is not None:
        ann.scheduled_for = ensure_utc(payload.scheduled_for)

    ann.updated_by_admin_id = admin.id
    ann.updated_at = ensure_utc(now_utc)

    db.add(
        AuditLog(
            admin_id=admin.id,
            admin_name=admin.name,
            admin_role=_role_label(admin.role),
            action="ANNOUNCEMENT_UPDATED",
            module="Announcements",
            affected_record=ann.title,
            description=f"{admin.name} updated announcement '{ann.title}' ({ann.status}).",
        )
    )
    db.commit()
    db.refresh(ann)
    return _to_admin_announcement_item(ann)


def publish_admin_announcement(
    db: Session,
    *,
    announcement_id: str,
    admin: Admin,
    now_utc: datetime,
) -> AdminAnnouncementItem:
    authoritative_utc = ensure_utc(now_utc)
    ann = db.scalar(
        select(Announcement).where(Announcement.id == announcement_id).with_for_update()
    )
    if ann is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Announcement not found.",
        )

    if ann.status == "published":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Announcement is already published.",
        )

    ann.status = "published"
    ann.published_at = authoritative_utc
    ann.archived_at = None
    ann.updated_by_admin_id = admin.id
    ann.updated_at = authoritative_utc

    active_student_ids = list(
        db.scalars(
            select(Student.id).where(Student.account_status == "active")
        ).all()
    )
    for student_id in active_student_ids:
        notif = Notification(
            student_id=student_id,
            type="announcement",
            title=ann.title[:255],
            message=ann.message,
            link="/dashboard",
            is_read=False,
            announcement_id=ann.id,
            is_demo=False,
            created_at=authoritative_utc,
        )
        try:
            with db.begin_nested():
                db.add(notif)
                db.flush()
        except IntegrityError:
            pass

    db.add(
        AuditLog(
            admin_id=admin.id,
            admin_name=admin.name,
            admin_role=_role_label(admin.role),
            action="ANNOUNCEMENT_PUBLISHED",
            module="Announcements",
            affected_record=ann.title,
            description=f"{admin.name} published announcement '{ann.title}'.",
        )
    )
    db.commit()
    db.refresh(ann)
    return _to_admin_announcement_item(ann)


def archive_admin_announcement(
    db: Session,
    *,
    announcement_id: str,
    admin: Admin,
    now_utc: datetime,
) -> AdminAnnouncementItem:
    authoritative_utc = ensure_utc(now_utc)
    ann = db.scalar(
        select(Announcement).where(Announcement.id == announcement_id).with_for_update()
    )
    if ann is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Announcement not found.",
        )

    if ann.status == "archived":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Announcement is already archived.",
        )

    ann.status = "archived"
    ann.archived_at = authoritative_utc
    ann.updated_by_admin_id = admin.id
    ann.updated_at = authoritative_utc

    db.add(
        AuditLog(
            admin_id=admin.id,
            admin_name=admin.name,
            admin_role=_role_label(admin.role),
            action="ANNOUNCEMENT_ARCHIVED",
            module="Announcements",
            affected_record=ann.title,
            description=f"{admin.name} archived announcement '{ann.title}'.",
        )
    )
    db.commit()
    db.refresh(ann)
    return _to_admin_announcement_item(ann)


def delete_admin_announcement(
    db: Session,
    *,
    announcement_id: str,
    admin: Admin,
) -> None:
    ann = db.scalar(
        select(Announcement).where(Announcement.id == announcement_id).with_for_update()
    )
    if ann is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Announcement not found.",
        )

    if ann.status != "draft":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only draft announcements can be deleted; archive published announcements instead.",
        )

    title = ann.title
    db.delete(ann)
    db.add(
        AuditLog(
            admin_id=admin.id,
            admin_name=admin.name,
            admin_role=_role_label(admin.role),
            action="ANNOUNCEMENT_DELETED",
            module="Announcements",
            affected_record=title,
            description=f"{admin.name} deleted draft announcement '{title}'.",
        )
    )
    db.commit()

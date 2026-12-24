from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import desc, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db_session
from app.models.admin import AdminAuditLog, AdminUserRestaurantScope
from app.models.enquiry import Enquiry, Feedback
from app.models.restaurant import Restaurant
from app.schemas.admin_inbox import (
    AdminEnquiryResponse,
    AdminFeedbackResponse,
    AdminInboxResponse,
    EnquiryStatus,
    EnquiryUpdateRequest,
    FeedbackStatus,
    FeedbackUpdateRequest,
)
from app.services.admin_auth import AdminPrincipal, _request_ip
from app.services.admin_management import has_restaurant_scope
from app.services.admin_rbac import require_any_permission, require_any_write_permission

router = APIRouter(prefix="/admin/inbox", tags=["admin site inbox"])


def _unavailable(exc: SQLAlchemyError) -> HTTPException:
    return HTTPException(status_code=503, detail="Inbox service temporarily unavailable")


def _audit(request: Request, principal: AdminPrincipal, action: str, restaurant_id: UUID, entity_id: UUID) -> AdminAuditLog:
    agent = request.headers.get("user-agent")
    return AdminAuditLog(
        admin_user_id=principal.id,
        restaurant_id=restaurant_id,
        action_code=action,
        entity_type="admin_inbox",
        entity_id=entity_id,
        after_json={"outcome": "success"},
        ip_address=_request_ip(request),
        user_agent=agent[:1024] if agent else None,
    )


def _scoped_branch_ids_query(principal: AdminPrincipal):
    return select(AdminUserRestaurantScope.restaurant_id).where(
        AdminUserRestaurantScope.admin_user_id == principal.id,
        AdminUserRestaurantScope.is_active.is_(True),
    )


def _serialize_enquiry(row: Enquiry, branch: Restaurant | None) -> AdminEnquiryResponse:
    return AdminEnquiryResponse(
        id=row.id,
        restaurant_id=row.restaurant_id,
        branch_name=branch.branch_name if branch else None,
        branch_code=branch.branch_code if branch else None,
        country_code=branch.country_code if branch else None,
        customer_name=row.customer_name,
        email=row.email,
        phone=row.phone,
        preferred_date=row.preferred_date,
        preferred_time=row.preferred_time,
        party_size=row.party_size,
        customer_message=row.customer_message,
        preferred_contact_method=row.preferred_contact_method,
        language_code=row.language_code,
        status=row.status,
        admin_notes=row.admin_notes,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _serialize_feedback(row: Feedback, branch: Restaurant | None) -> AdminFeedbackResponse:
    return AdminFeedbackResponse(
        id=row.id,
        restaurant_id=row.restaurant_id,
        branch_name=branch.branch_name if branch else None,
        branch_code=branch.branch_code if branch else None,
        country_code=branch.country_code if branch else None,
        customer_name=row.customer_name,
        rating=row.rating,
        feedback_message=row.feedback_message,
        visit_date=row.visit_date,
        language_code=row.language_code,
        publication_status=row.publication_status,
        admin_response=row.admin_response,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


@router.get("", response_model=AdminInboxResponse)
async def get_inbox(
    limit: int = Query(default=100, ge=1, le=200),
    restaurant_id: UUID | None = Query(default=None),
    enquiry_status: EnquiryStatus | None = Query(default=None),
    feedback_status: FeedbackStatus | None = Query(default=None),
    principal: AdminPrincipal = Depends(require_any_permission("inbox.manage", "dashboard.read")),
    session: AsyncSession = Depends(get_db_session),
) -> AdminInboxResponse:
    try:
        if restaurant_id is not None and not await has_restaurant_scope(session, principal, restaurant_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Branch access is not permitted")

        scoped_ids = _scoped_branch_ids_query(principal)
        eq_stmt = (
            select(Enquiry, Restaurant)
            .join(Restaurant, Restaurant.id == Enquiry.restaurant_id)
            .where(Enquiry.restaurant_id.in_(scoped_ids))
            .order_by(desc(Enquiry.created_at))
            .limit(limit)
        )
        fb_stmt = (
            select(Feedback, Restaurant)
            .join(Restaurant, Restaurant.id == Feedback.restaurant_id)
            .where(Feedback.restaurant_id.in_(scoped_ids))
            .order_by(desc(Feedback.created_at))
            .limit(limit)
        )
        if restaurant_id is not None:
            eq_stmt = eq_stmt.where(Enquiry.restaurant_id == restaurant_id)
            fb_stmt = fb_stmt.where(Feedback.restaurant_id == restaurant_id)
        if enquiry_status is not None:
            eq_stmt = eq_stmt.where(Enquiry.status == enquiry_status)
        if feedback_status is not None:
            fb_stmt = fb_stmt.where(Feedback.publication_status == feedback_status)

        enquiries = (await session.execute(eq_stmt)).all()
        feedback = (await session.execute(fb_stmt)).all()
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    return AdminInboxResponse(
        enquiries=[_serialize_enquiry(item, branch) for item, branch in enquiries],
        feedback=[_serialize_feedback(item, branch) for item, branch in feedback],
    )


@router.patch("/enquiries/{enquiry_id}", response_model=AdminEnquiryResponse)
async def patch_enquiry(
    enquiry_id: UUID,
    payload: EnquiryUpdateRequest,
    request: Request,
    principal: AdminPrincipal = Depends(require_any_write_permission("inbox.manage", "dashboard.read")),
    session: AsyncSession = Depends(get_db_session),
) -> AdminEnquiryResponse:
    try:
        pair = (
            await session.execute(
                select(Enquiry, Restaurant)
                .join(Restaurant, Restaurant.id == Enquiry.restaurant_id)
                .where(Enquiry.id == enquiry_id)
            )
        ).first()
        if pair is None:
            raise HTTPException(status_code=404, detail="Enquiry not found")
        row, branch = pair
        if not await has_restaurant_scope(session, principal, row.restaurant_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Branch access is not permitted")
        if payload.status is not None:
            row.status = payload.status
        if payload.admin_notes is not None:
            cleaned = payload.admin_notes.strip()
            row.admin_notes = cleaned or None
        session.add(_audit(request, principal, "inbox.enquiry.updated", row.restaurant_id, row.id))
        await session.commit()
        await session.refresh(row)
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        await session.rollback()
        raise _unavailable(exc) from exc
    return _serialize_enquiry(row, branch)


@router.patch("/feedback/{feedback_id}", response_model=AdminFeedbackResponse)
async def patch_feedback(
    feedback_id: UUID,
    payload: FeedbackUpdateRequest,
    request: Request,
    principal: AdminPrincipal = Depends(require_any_write_permission("inbox.manage", "dashboard.read")),
    session: AsyncSession = Depends(get_db_session),
) -> AdminFeedbackResponse:
    try:
        pair = (
            await session.execute(
                select(Feedback, Restaurant)
                .join(Restaurant, Restaurant.id == Feedback.restaurant_id)
                .where(Feedback.id == feedback_id)
            )
        ).first()
        if pair is None:
            raise HTTPException(status_code=404, detail="Feedback not found")
        row, branch = pair
        if not await has_restaurant_scope(session, principal, row.restaurant_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Branch access is not permitted")
        if payload.publication_status is not None:
            row.publication_status = payload.publication_status
        if payload.admin_response is not None:
            cleaned = payload.admin_response.strip()
            row.admin_response = cleaned or None
        session.add(_audit(request, principal, "inbox.feedback.updated", row.restaurant_id, row.id))
        await session.commit()
        await session.refresh(row)
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        await session.rollback()
        raise _unavailable(exc) from exc
    return _serialize_feedback(row, branch)

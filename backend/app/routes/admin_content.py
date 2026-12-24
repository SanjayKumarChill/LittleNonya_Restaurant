from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.database import get_db_session
from app.schemas.admin_content import (
    AvailabilityInput,
    AvailabilityResponse,
    AvailabilityUpdateRequest,
    CategoryCreateRequest,
    CategoryResponse,
    CategoryUpdateRequest,
    CollectionCreateRequest,
    CollectionResponse,
    CollectionUpdateRequest,
    ItemCreateRequest,
    ItemResponse,
    ItemUpdateRequest,
    PriceInput,
    PriceResponse,
    PriceUpdateRequest,
    SpecialItemCreateRequest,
    SpecialItemResponse,
    SpecialItemUpdateRequest,
)
from app.services.admin_auth import AdminPrincipal
from app.services.admin_content import (
    create_category,
    create_collection,
    create_item,
    create_menu_availability,
    create_menu_price,
    create_special_availability,
    create_special_item,
    create_special_price,
    deactivate_category,
    deactivate_collection,
    deactivate_item,
    deactivate_special_item,
    delete_collection_permanently,
    delete_special_item_permanently,
    get_category_detail,
    get_collection_detail,
    get_item_detail,
    get_special_item_detail,
    list_categories,
    list_collections,
    list_items,
    list_menu_availability,
    list_menu_prices,
    list_special_availability,
    list_special_items,
    list_special_prices,
    restore_category,
    restore_collection,
    restore_item,
    restore_special_item,
    update_category,
    update_collection,
    update_item,
    update_menu_availability,
    update_menu_price,
    update_special_availability,
    update_special_item,
    update_special_price,
)
from app.services.admin_rbac import require_permission, require_write_permission

router = APIRouter(prefix="/admin", tags=["admin content management"])
logger = get_logger(__name__)
MENU = "menu.manage"
SPECIAL = "special.manage"


def _unavailable(exc: SQLAlchemyError) -> HTTPException:
    return HTTPException(status_code=503, detail="Content management service temporarily unavailable")


def _not_found(detail: str = "Content not found") -> HTTPException:
    return HTTPException(status_code=404, detail=detail)


def _classify_integrity_error(exc: IntegrityError) -> HTTPException:
    orig = getattr(exc, "orig", exc)
    pgcode = getattr(orig, "sqlstate", None) or getattr(orig, "pgcode", None)
    constraint = str(getattr(getattr(orig, "diag", None), "constraint_name", None) or "")
    text = f"{constraint} {orig}".lower()
    logger.warning("Admin content integrity error (code=%s, constraint=%s)", pgcode, constraint or "unknown")

    if pgcode == "23503" or "foreignkeyviolation" in text or "foreign key" in text:
        if "language_code" in text:
            return HTTPException(
                status_code=400,
                detail="Language code is not configured in the database (expected 'en' or 'zh-Hans').",
            )
        return HTTPException(status_code=400, detail="Referenced parent record does not exist.")

    if pgcode == "23514" or "checkviolation" in text or "check constraint" in text:
        if "image_url" in text:
            return HTTPException(
                status_code=400,
                detail="Image URL rejected by database constraint. Apply migration a9f4c2d1e8b3 for uploaded images, or use an https:// URL.",
            )
        return HTTPException(
            status_code=400,
            detail="One or more fields violate format rules (use lowercase letters, numbers, and hyphens for codes).",
        )

    if pgcode == "23505" or "uniqueviolation" in text or "duplicate key" in text or "unique constraint" in text:
        if "category_code" in text:
            return HTTPException(
                status_code=409,
                detail="A menu category with this category code already exists. Use a different code or edit/restore the existing category.",
            )
        if "item_code" in text:
            return HTTPException(
                status_code=409,
                detail="An item with this code already exists. Use a different code or edit/restore the existing item.",
            )
        if "collection_code" in text:
            return HTTPException(
                status_code=409,
                detail="A special collection with this code already exists. Use a different code.",
            )
        if "price_effective_from" in text:
            return HTTPException(
                status_code=409,
                detail="A price for this branch and effective date already exists.",
            )
        if "availability_effective_from" in text:
            return HTTPException(
                status_code=409,
                detail="An availability record for this branch and effective date already exists.",
            )
        if "name_lower" in text or "title_lower" in text:
            return HTTPException(
                status_code=409,
                detail="Duplicate title or name for this language.",
            )

    return HTTPException(status_code=409, detail="Content conflicts with an existing record")


async def _handle_write(fn, *args):
    session = args[0] if args else None
    try:
        return await fn(*args)
    except IntegrityError as exc:
        if session is not None:
            await session.rollback()
        raise _classify_integrity_error(exc) from exc
    except SQLAlchemyError as exc:
        if session is not None:
            await session.rollback()
        raise _unavailable(exc) from exc


@router.get("/menu/categories", response_model=list[CategoryResponse])
async def get_categories(
    include_deleted: bool = False,
    principal: AdminPrincipal = Depends(require_permission(MENU)),
    session: AsyncSession = Depends(get_db_session),
):
    try:
        return await list_categories(session, include_deleted)
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc


@router.post("/menu/categories", response_model=CategoryResponse, status_code=201)
async def post_category(
    request: Request,
    payload: CategoryCreateRequest,
    principal: AdminPrincipal = Depends(require_write_permission(MENU)),
    session: AsyncSession = Depends(get_db_session),
):
    return await _handle_write(create_category, session, request, principal, payload)


@router.get("/menu/categories/{category_id}", response_model=CategoryResponse)
async def get_category(
    category_id: UUID,
    principal: AdminPrincipal = Depends(require_permission(MENU)),
    session: AsyncSession = Depends(get_db_session),
):
    try:
        row = await get_category_detail(session, category_id)
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    if row is None:
        raise _not_found("Menu category not found")
    return row


@router.patch("/menu/categories/{category_id}", response_model=CategoryResponse)
async def patch_category(
    category_id: UUID,
    request: Request,
    payload: CategoryUpdateRequest,
    principal: AdminPrincipal = Depends(require_write_permission(MENU)),
    session: AsyncSession = Depends(get_db_session),
):
    result = await _handle_write(update_category, session, request, principal, category_id, payload)
    if result is None:
        raise _not_found("Menu category not found")
    return result


@router.delete("/menu/categories/{category_id}", status_code=204)
async def delete_category(
    category_id: UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_write_permission(MENU)),
    session: AsyncSession = Depends(get_db_session),
):
    if not await _handle_write(deactivate_category, session, request, principal, category_id):
        raise _not_found("Menu category not found")


@router.post("/menu/categories/{category_id}/restore", response_model=CategoryResponse)
async def post_restore_category(
    category_id: UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_write_permission(MENU)),
    session: AsyncSession = Depends(get_db_session),
):
    result = await _handle_write(restore_category, session, request, principal, category_id)
    if result is None:
        raise _not_found("Menu category not found")
    return result


@router.get("/menu/items", response_model=list[ItemResponse])
async def get_items(
    category_id: UUID | None = None,
    include_deleted: bool = False,
    principal: AdminPrincipal = Depends(require_permission(MENU)),
    session: AsyncSession = Depends(get_db_session),
):
    try:
        return await list_items(session, category_id, include_deleted)
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc


@router.post("/menu/items", response_model=ItemResponse, status_code=201)
async def post_item(
    request: Request,
    payload: ItemCreateRequest,
    principal: AdminPrincipal = Depends(require_write_permission(MENU)),
    session: AsyncSession = Depends(get_db_session),
):
    result = await _handle_write(create_item, session, request, principal, payload)
    if result is None:
        raise _not_found("Menu category not found")
    return result


@router.get("/menu/items/{item_id}", response_model=ItemResponse)
async def get_item(
    item_id: UUID,
    principal: AdminPrincipal = Depends(require_permission(MENU)),
    session: AsyncSession = Depends(get_db_session),
):
    try:
        row = await get_item_detail(session, item_id)
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    if row is None:
        raise _not_found("Menu item not found")
    return row


@router.patch("/menu/items/{item_id}", response_model=ItemResponse)
async def patch_item(
    item_id: UUID,
    request: Request,
    payload: ItemUpdateRequest,
    principal: AdminPrincipal = Depends(require_write_permission(MENU)),
    session: AsyncSession = Depends(get_db_session),
):
    result = await _handle_write(update_item, session, request, principal, item_id, payload)
    if result is None:
        raise _not_found("Menu item or category not found")
    return result


@router.delete("/menu/items/{item_id}", status_code=204)
async def delete_item(
    item_id: UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_write_permission(MENU)),
    session: AsyncSession = Depends(get_db_session),
):
    if not await _handle_write(deactivate_item, session, request, principal, item_id):
        raise _not_found("Menu item not found")


@router.post("/menu/items/{item_id}/restore", response_model=ItemResponse)
async def post_restore_item(
    item_id: UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_write_permission(MENU)),
    session: AsyncSession = Depends(get_db_session),
):
    result = await _handle_write(restore_item, session, request, principal, item_id)
    if result is None:
        raise _not_found("Menu item not found")
    return result


@router.get("/menu/items/{item_id}/prices", response_model=list[PriceResponse])
async def get_menu_prices(
    item_id: UUID,
    restaurant_id: UUID | None = Query(default=None),
    principal: AdminPrincipal = Depends(require_permission(MENU)),
    session: AsyncSession = Depends(get_db_session),
):
    try:
        rows = await list_menu_prices(session, principal, item_id, restaurant_id)
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    if rows is None:
        raise HTTPException(status_code=403, detail="Branch access is not permitted")
    return rows


@router.post("/menu/items/{item_id}/prices", response_model=PriceResponse, status_code=201)
async def post_menu_price(
    item_id: UUID,
    request: Request,
    payload: PriceInput,
    principal: AdminPrincipal = Depends(require_write_permission(MENU)),
    session: AsyncSession = Depends(get_db_session),
):
    result = await _handle_write(create_menu_price, session, request, principal, item_id, payload)
    if result is None:
        raise HTTPException(status_code=403, detail="Branch access or menu item is not permitted")
    return result


@router.get("/menu/items/{item_id}/availability", response_model=list[AvailabilityResponse])
async def get_menu_availability(
    item_id: UUID,
    restaurant_id: UUID | None = Query(default=None),
    principal: AdminPrincipal = Depends(require_permission(MENU)),
    session: AsyncSession = Depends(get_db_session),
):
    try:
        rows = await list_menu_availability(session, principal, item_id, restaurant_id)
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    if rows is None:
        raise HTTPException(status_code=403, detail="Branch access is not permitted")
    return rows


@router.post("/menu/items/{item_id}/availability", response_model=AvailabilityResponse, status_code=201)
async def post_menu_availability(
    item_id: UUID,
    request: Request,
    payload: AvailabilityInput,
    principal: AdminPrincipal = Depends(require_write_permission(MENU)),
    session: AsyncSession = Depends(get_db_session),
):
    result = await _handle_write(create_menu_availability, session, request, principal, item_id, payload)
    if result is None:
        raise HTTPException(status_code=403, detail="Branch access or menu item is not permitted")
    return result


@router.patch("/menu/prices/{price_id}", response_model=PriceResponse)
async def patch_menu_price(
    price_id: UUID,
    request: Request,
    payload: PriceUpdateRequest,
    principal: AdminPrincipal = Depends(require_write_permission(MENU)),
    session: AsyncSession = Depends(get_db_session),
):
    result = await _handle_write(update_menu_price, session, request, principal, price_id, payload)
    if result is None:
        raise HTTPException(status_code=403, detail="Branch access or price record is not permitted")
    return result


@router.patch("/menu/availability/{availability_id}", response_model=AvailabilityResponse)
async def patch_menu_availability(
    availability_id: UUID,
    request: Request,
    payload: AvailabilityUpdateRequest,
    principal: AdminPrincipal = Depends(require_write_permission(MENU)),
    session: AsyncSession = Depends(get_db_session),
):
    result = await _handle_write(update_menu_availability, session, request, principal, availability_id, payload)
    if result is None:
        raise HTTPException(status_code=403, detail="Branch access or availability record is not permitted")
    return result


@router.get("/special-collections", response_model=list[CollectionResponse])
async def get_collections(
    include_deleted: bool = False,
    principal: AdminPrincipal = Depends(require_permission(SPECIAL)),
    session: AsyncSession = Depends(get_db_session),
):
    try:
        return await list_collections(session, include_deleted)
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc


@router.post("/special-collections", response_model=CollectionResponse, status_code=201)
async def post_collection(
    request: Request,
    payload: CollectionCreateRequest,
    principal: AdminPrincipal = Depends(require_write_permission(SPECIAL)),
    session: AsyncSession = Depends(get_db_session),
):
    return await _handle_write(create_collection, session, request, principal, payload)


@router.get("/special-collections/{collection_id}", response_model=CollectionResponse)
async def get_collection(
    collection_id: UUID,
    principal: AdminPrincipal = Depends(require_permission(SPECIAL)),
    session: AsyncSession = Depends(get_db_session),
):
    try:
        row = await get_collection_detail(session, collection_id)
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    if row is None:
        raise _not_found("Special collection not found")
    return row


@router.patch("/special-collections/{collection_id}", response_model=CollectionResponse)
async def patch_collection(
    collection_id: UUID,
    request: Request,
    payload: CollectionUpdateRequest,
    principal: AdminPrincipal = Depends(require_write_permission(SPECIAL)),
    session: AsyncSession = Depends(get_db_session),
):
    result = await _handle_write(update_collection, session, request, principal, collection_id, payload)
    if result is None:
        raise _not_found("Special collection not found")
    return result


@router.delete("/special-collections/{collection_id}", status_code=204)
async def delete_collection(
    collection_id: UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_write_permission(SPECIAL)),
    session: AsyncSession = Depends(get_db_session),
):
    if not await _handle_write(deactivate_collection, session, request, principal, collection_id):
        raise _not_found("Special collection not found")


@router.post("/special-collections/{collection_id}/restore", response_model=CollectionResponse)
async def post_restore_collection(
    collection_id: UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_write_permission(SPECIAL)),
    session: AsyncSession = Depends(get_db_session),
):
    result = await _handle_write(restore_collection, session, request, principal, collection_id)
    if result is None:
        raise _not_found("Special collection not found")
    return result


@router.delete("/special-collections/{collection_id}/permanent", status_code=204)
async def delete_collection_permanent(
    collection_id: UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_write_permission(SPECIAL)),
    session: AsyncSession = Depends(get_db_session),
):
    if not await _handle_write(delete_collection_permanently, session, request, principal, collection_id):
        raise _not_found("Special collection not found")


@router.get("/special-items", response_model=list[SpecialItemResponse])
async def get_special_items(
    collection_id: UUID | None = None,
    include_deleted: bool = False,
    principal: AdminPrincipal = Depends(require_permission(SPECIAL)),
    session: AsyncSession = Depends(get_db_session),
):
    try:
        return await list_special_items(session, collection_id, include_deleted)
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc


@router.post("/special-items", response_model=SpecialItemResponse, status_code=201)
async def post_special_item(
    request: Request,
    payload: SpecialItemCreateRequest,
    principal: AdminPrincipal = Depends(require_write_permission(SPECIAL)),
    session: AsyncSession = Depends(get_db_session),
):
    result = await _handle_write(create_special_item, session, request, principal, payload)
    if result is None:
        raise _not_found("Special collection not found")
    return result


@router.get("/special-items/{item_id}", response_model=SpecialItemResponse)
async def get_special_item(
    item_id: UUID,
    principal: AdminPrincipal = Depends(require_permission(SPECIAL)),
    session: AsyncSession = Depends(get_db_session),
):
    try:
        row = await get_special_item_detail(session, item_id)
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    if row is None:
        raise _not_found("Special item not found")
    return row


@router.patch("/special-items/{item_id}", response_model=SpecialItemResponse)
async def patch_special_item(
    item_id: UUID,
    request: Request,
    payload: SpecialItemUpdateRequest,
    principal: AdminPrincipal = Depends(require_write_permission(SPECIAL)),
    session: AsyncSession = Depends(get_db_session),
):
    result = await _handle_write(update_special_item, session, request, principal, item_id, payload)
    if result is None:
        raise _not_found("Special item or collection not found")
    return result


@router.delete("/special-items/{item_id}", status_code=204)
async def delete_special_item(
    item_id: UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_write_permission(SPECIAL)),
    session: AsyncSession = Depends(get_db_session),
):
    if not await _handle_write(deactivate_special_item, session, request, principal, item_id):
        raise _not_found("Special item not found")


@router.post("/special-items/{item_id}/restore", response_model=SpecialItemResponse)
async def post_restore_special_item(
    item_id: UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_write_permission(SPECIAL)),
    session: AsyncSession = Depends(get_db_session),
):
    result = await _handle_write(restore_special_item, session, request, principal, item_id)
    if result is None:
        raise _not_found("Special item not found")
    return result


@router.delete("/special-items/{item_id}/permanent", status_code=204)
async def delete_special_item_permanent(
    item_id: UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_write_permission(SPECIAL)),
    session: AsyncSession = Depends(get_db_session),
):
    if not await _handle_write(delete_special_item_permanently, session, request, principal, item_id):
        raise _not_found("Special item not found")


@router.get("/special-items/{item_id}/prices", response_model=list[PriceResponse])
async def get_special_prices(
    item_id: UUID,
    restaurant_id: UUID | None = Query(default=None),
    principal: AdminPrincipal = Depends(require_permission(SPECIAL)),
    session: AsyncSession = Depends(get_db_session),
):
    try:
        rows = await list_special_prices(session, principal, item_id, restaurant_id)
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    if rows is None:
        raise HTTPException(status_code=403, detail="Branch access is not permitted")
    return rows


@router.post("/special-items/{item_id}/prices", response_model=PriceResponse, status_code=201)
async def post_special_price(
    item_id: UUID,
    request: Request,
    payload: PriceInput,
    principal: AdminPrincipal = Depends(require_write_permission(SPECIAL)),
    session: AsyncSession = Depends(get_db_session),
):
    result = await _handle_write(create_special_price, session, request, principal, item_id, payload)
    if result is None:
        raise HTTPException(status_code=403, detail="Branch access or special item is not permitted")
    return result


@router.get("/special-items/{item_id}/availability", response_model=list[AvailabilityResponse])
async def get_special_availability(
    item_id: UUID,
    restaurant_id: UUID | None = Query(default=None),
    principal: AdminPrincipal = Depends(require_permission(SPECIAL)),
    session: AsyncSession = Depends(get_db_session),
):
    try:
        rows = await list_special_availability(session, principal, item_id, restaurant_id)
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    if rows is None:
        raise HTTPException(status_code=403, detail="Branch access is not permitted")
    return rows


@router.post("/special-items/{item_id}/availability", response_model=AvailabilityResponse, status_code=201)
async def post_special_availability(
    item_id: UUID,
    request: Request,
    payload: AvailabilityInput,
    principal: AdminPrincipal = Depends(require_write_permission(SPECIAL)),
    session: AsyncSession = Depends(get_db_session),
):
    result = await _handle_write(create_special_availability, session, request, principal, item_id, payload)
    if result is None:
        raise HTTPException(status_code=403, detail="Branch access or special item is not permitted")
    return result


@router.patch("/special/prices/{price_id}", response_model=PriceResponse)
async def patch_special_price(
    price_id: UUID,
    request: Request,
    payload: PriceUpdateRequest,
    principal: AdminPrincipal = Depends(require_write_permission(SPECIAL)),
    session: AsyncSession = Depends(get_db_session),
):
    result = await _handle_write(update_special_price, session, request, principal, price_id, payload)
    if result is None:
        raise HTTPException(status_code=403, detail="Branch access or price record is not permitted")
    return result


@router.patch("/special/availability/{availability_id}", response_model=AvailabilityResponse)
async def patch_special_availability(
    availability_id: UUID,
    request: Request,
    payload: AvailabilityUpdateRequest,
    principal: AdminPrincipal = Depends(require_write_permission(SPECIAL)),
    session: AsyncSession = Depends(get_db_session),
):
    result = await _handle_write(update_special_availability, session, request, principal, availability_id, payload)
    if result is None:
        raise HTTPException(status_code=403, detail="Branch access or availability record is not permitted")
    return result

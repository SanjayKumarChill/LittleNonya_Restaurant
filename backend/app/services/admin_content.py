from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from fastapi import Request
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.admin import AdminAuditLog, AdminUserRestaurantScope
from app.models.menu import (
    MenuCategory,
    MenuCategoryTranslation,
    MenuItem,
    MenuItemAvailability,
    MenuItemTranslation,
    MenuPrice,
)
from app.models.restaurant import Restaurant
from app.models.special import (
    SpecialCollection,
    SpecialCollectionTranslation,
    SpecialItem,
    SpecialItemAvailability,
    SpecialItemPrice,
    SpecialItemTranslation,
)
from app.schemas.admin_content import (
    AvailabilityInput,
    AvailabilityUpdateRequest,
    CategoryCreateRequest,
    CategoryUpdateRequest,
    CollectionCreateRequest,
    CollectionUpdateRequest,
    ItemCreateRequest,
    ItemUpdateRequest,
    PriceInput,
    PriceUpdateRequest,
    SpecialItemCreateRequest,
    SpecialItemUpdateRequest,
)
from app.services.admin_auth import AdminPrincipal, _request_ip
from app.services.admin_management import has_restaurant_scope


def _audit(request: Request, principal: AdminPrincipal, action: str, entity_id: UUID | None, restaurant_id: UUID | None = None) -> AdminAuditLog:
    agent = request.headers.get("user-agent")
    return AdminAuditLog(
        admin_user_id=principal.id,
        restaurant_id=restaurant_id,
        action_code=action,
        entity_type="menu_content",
        entity_id=entity_id,
        after_json={"outcome": "success"},
        ip_address=_request_ip(request),
        user_agent=agent[:1024] if agent else None,
    )


async def _replace_translations(session: AsyncSession, model, foreign_field: str, entity_id: UUID, values, *, title_field: str = "name") -> None:
    await session.execute(delete(model).where(getattr(model, foreign_field) == entity_id))
    for value in values:
        data = {
            foreign_field: entity_id,
            "language_code": value.language_code,
            title_field: value.name,
            "description": value.description,
        }
        session.add(model(**data))


async def _merge_translations(session: AsyncSession, model, foreign_field: str, entity_id: UUID, values, *, title_field: str = "name") -> None:
    """Upsert only the languages included in the payload; leave the other language untouched."""
    existing_rows = (
        await session.execute(select(model).where(getattr(model, foreign_field) == entity_id))
    ).scalars().all()
    by_lang = {row.language_code: row for row in existing_rows}
    for value in values:
        current = by_lang.get(value.language_code)
        if current is None:
            session.add(
                model(
                    **{
                        foreign_field: entity_id,
                        "language_code": value.language_code,
                        title_field: value.name,
                        "description": value.description,
                    }
                )
            )
        else:
            setattr(current, title_field, value.name)
            current.description = value.description


async def _attach_translations(session: AsyncSession, rows: list, model, foreign_field: str, *, title_field: str = "name") -> list[dict]:
    if not rows:
        return []
    ids = [row.id for row in rows]
    tr_rows = (
        await session.execute(
            select(model).where(getattr(model, foreign_field).in_(ids))
        )
    ).scalars().all()
    by_id: dict[UUID, list[dict]] = {row.id: [] for row in rows}
    for tr in tr_rows:
        by_id.setdefault(getattr(tr, foreign_field), []).append({
            "language_code": tr.language_code,
            "name": getattr(tr, title_field),
            "description": tr.description,
        })
    result: list[dict] = []
    for row in rows:
        payload = {col.name: getattr(row, col.name) for col in row.__table__.columns}
        payload["translations"] = sorted(by_id.get(row.id, []), key=lambda item: item["language_code"])
        result.append(payload)
    return result


async def _scoped_restaurant_ids(session: AsyncSession, principal: AdminPrincipal):
    return select(AdminUserRestaurantScope.restaurant_id).where(
        AdminUserRestaurantScope.admin_user_id == principal.id,
        AdminUserRestaurantScope.is_active.is_(True),
    )


async def _serialize_category(session: AsyncSession, row: MenuCategory) -> dict:
    return (await _attach_translations(session, [row], MenuCategoryTranslation, "category_id"))[0]


async def _serialize_item(session: AsyncSession, row: MenuItem) -> dict:
    return (await _attach_translations(session, [row], MenuItemTranslation, "item_id"))[0]


async def _serialize_collection(session: AsyncSession, row: SpecialCollection) -> dict:
    return (await _attach_translations(session, [row], SpecialCollectionTranslation, "collection_id", title_field="title"))[0]


async def _serialize_special_item(session: AsyncSession, row: SpecialItem) -> dict:
    return (await _attach_translations(session, [row], SpecialItemTranslation, "special_item_id"))[0]


async def create_category(session, request, principal, payload: CategoryCreateRequest):
    category = MenuCategory(category_code=payload.category_code, sort_order=payload.sort_order, is_active=payload.is_active)
    session.add(category)
    await session.flush()
    await _replace_translations(session, MenuCategoryTranslation, "category_id", category.id, payload.translations)
    session.add(_audit(request, principal, "menu.category.created", category.id))
    await session.commit()
    await session.refresh(category)
    return await _serialize_category(session, category)


async def get_category_detail(session, category_id: UUID):
    row = (await session.execute(select(MenuCategory).where(MenuCategory.id == category_id))).scalar_one_or_none()
    if row is None:
        return None
    return await _serialize_category(session, row)


async def update_category(session, request, principal, category_id: UUID, payload: CategoryUpdateRequest):
    category = (await session.execute(select(MenuCategory).where(MenuCategory.id == category_id, MenuCategory.deleted_at.is_(None)))).scalar_one_or_none()
    if not category:
        return None
    for field, value in payload.model_dump(exclude_unset=True, exclude={"translations"}).items():
        setattr(category, field, value)
    if payload.translations is not None:
        await _merge_translations(session, MenuCategoryTranslation, "category_id", category_id, payload.translations)
    session.add(_audit(request, principal, "menu.category.updated", category_id))
    await session.commit()
    await session.refresh(category)
    return await _serialize_category(session, category)


async def list_categories(session, include_deleted=False):
    stmt = select(MenuCategory).order_by(MenuCategory.sort_order, MenuCategory.category_code)
    if not include_deleted:
        stmt = stmt.where(MenuCategory.deleted_at.is_(None))
    rows = list((await session.execute(stmt)).scalars().all())
    return await _attach_translations(session, rows, MenuCategoryTranslation, "category_id")


async def deactivate_category(session, request, principal, category_id):
    result = await session.execute(
        update(MenuCategory)
        .where(MenuCategory.id == category_id, MenuCategory.deleted_at.is_(None))
        .values(is_active=False, deleted_at=datetime.now(timezone.utc))
        .returning(MenuCategory.id)
    )
    if not result.first():
        return False
    session.add(_audit(request, principal, "menu.category.deactivated", category_id))
    await session.commit()
    return True


async def restore_category(session, request, principal, category_id):
    row = (await session.execute(select(MenuCategory).where(MenuCategory.id == category_id))).scalar_one_or_none()
    if not row:
        return None
    row.deleted_at = None
    row.is_active = True
    session.add(_audit(request, principal, "menu.category.restored", category_id))
    await session.commit()
    await session.refresh(row)
    return await _serialize_category(session, row)


async def create_item(session, request, principal, payload: ItemCreateRequest):
    if (await session.execute(select(MenuCategory.id).where(MenuCategory.id == payload.category_id, MenuCategory.deleted_at.is_(None)))).first() is None:
        return None
    data = payload.model_dump(exclude={"translations"})
    data["image_url"] = str(data["image_url"]) if data.get("image_url") else None
    item = MenuItem(**data)
    session.add(item)
    await session.flush()
    await _replace_translations(session, MenuItemTranslation, "item_id", item.id, payload.translations)
    session.add(_audit(request, principal, "menu.item.created", item.id))
    await session.commit()
    await session.refresh(item)
    return await _serialize_item(session, item)


async def get_item_detail(session, item_id: UUID):
    row = (await session.execute(select(MenuItem).where(MenuItem.id == item_id))).scalar_one_or_none()
    if row is None:
        return None
    return await _serialize_item(session, row)


async def update_item(session, request, principal, item_id: UUID, payload: ItemUpdateRequest):
    item = (await session.execute(select(MenuItem).where(MenuItem.id == item_id, MenuItem.deleted_at.is_(None)))).scalar_one_or_none()
    if not item:
        return None
    values = payload.model_dump(exclude_unset=True, exclude={"translations"})
    if "category_id" in values and (await session.execute(select(MenuCategory.id).where(MenuCategory.id == values["category_id"], MenuCategory.deleted_at.is_(None)))).first() is None:
        return None
    if "image_url" in values and values["image_url"] is not None:
        values["image_url"] = str(values["image_url"])
    for field, value in values.items():
        setattr(item, field, value)
    if payload.translations is not None:
        await _merge_translations(session, MenuItemTranslation, "item_id", item_id, payload.translations)
    session.add(_audit(request, principal, "menu.item.updated", item_id))
    await session.commit()
    await session.refresh(item)
    return await _serialize_item(session, item)


async def list_items(session, category_id=None, include_deleted=False):
    stmt = select(MenuItem).order_by(MenuItem.sort_order, MenuItem.item_code)
    if not include_deleted:
        stmt = stmt.where(MenuItem.deleted_at.is_(None))
    if category_id:
        stmt = stmt.where(MenuItem.category_id == category_id)
    rows = list((await session.execute(stmt)).scalars().all())
    return await _attach_translations(session, rows, MenuItemTranslation, "item_id")


async def deactivate_item(session, request, principal, item_id):
    result = await session.execute(
        update(MenuItem)
        .where(MenuItem.id == item_id, MenuItem.deleted_at.is_(None))
        .values(availability_status="discontinued", deleted_at=datetime.now(timezone.utc))
        .returning(MenuItem.id)
    )
    if not result.first():
        return False
    session.add(_audit(request, principal, "menu.item.deactivated", item_id))
    await session.commit()
    return True


async def restore_item(session, request, principal, item_id):
    row = (await session.execute(select(MenuItem).where(MenuItem.id == item_id))).scalar_one_or_none()
    if not row:
        return None
    row.deleted_at = None
    row.availability_status = "active"
    session.add(_audit(request, principal, "menu.item.restored", item_id))
    await session.commit()
    await session.refresh(row)
    return await _serialize_item(session, row)


async def _branch(session, principal, restaurant_id):
    return await has_restaurant_scope(session, principal, restaurant_id)


async def list_menu_prices(session, principal: AdminPrincipal, item_id: UUID, restaurant_id: UUID | None = None):
    if restaurant_id is not None and not await _branch(session, principal, restaurant_id):
        return None
    stmt = select(MenuPrice).where(
        MenuPrice.menu_item_id == item_id,
        MenuPrice.restaurant_id.in_(await _scoped_restaurant_ids(session, principal)),
    ).order_by(MenuPrice.effective_from.desc(), MenuPrice.id.desc())
    if restaurant_id is not None:
        stmt = stmt.where(MenuPrice.restaurant_id == restaurant_id)
    return list((await session.execute(stmt)).scalars().all())


async def list_menu_availability(session, principal: AdminPrincipal, item_id: UUID, restaurant_id: UUID | None = None):
    if restaurant_id is not None and not await _branch(session, principal, restaurant_id):
        return None
    stmt = select(MenuItemAvailability).where(
        MenuItemAvailability.menu_item_id == item_id,
        MenuItemAvailability.restaurant_id.in_(await _scoped_restaurant_ids(session, principal)),
    ).order_by(MenuItemAvailability.effective_from.desc(), MenuItemAvailability.id.desc())
    if restaurant_id is not None:
        stmt = stmt.where(MenuItemAvailability.restaurant_id == restaurant_id)
    return list((await session.execute(stmt)).scalars().all())


async def create_menu_price(session, request, principal, item_id, payload: PriceInput):
    if not await _branch(session, principal, payload.restaurant_id):
        return None
    if (await session.execute(select(MenuItem.id).where(MenuItem.id == item_id, MenuItem.deleted_at.is_(None)))).first() is None:
        return None
    restaurant = (await session.execute(select(Restaurant.currency_code).where(Restaurant.id == payload.restaurant_id, Restaurant.is_active.is_(True), Restaurant.deleted_at.is_(None)))).first()
    if not restaurant or restaurant[0] not in {"CNY", "SGD"}:
        return None
    price = MenuPrice(menu_item_id=item_id, restaurant_id=payload.restaurant_id, currency_code=restaurant[0], price=payload.price, effective_from=payload.effective_from, effective_until=payload.effective_until, is_active=payload.is_active)
    session.add(price)
    await session.flush()
    session.add(_audit(request, principal, "menu.price.created", price.id, payload.restaurant_id))
    await session.commit()
    await session.refresh(price)
    return price


async def create_menu_availability(session, request, principal, item_id, payload: AvailabilityInput):
    if not await _branch(session, principal, payload.restaurant_id):
        return None
    if (await session.execute(select(MenuItem.id).where(MenuItem.id == item_id, MenuItem.deleted_at.is_(None)))).first() is None:
        return None
    row = MenuItemAvailability(menu_item_id=item_id, **payload.model_dump())
    session.add(row)
    await session.flush()
    session.add(_audit(request, principal, "menu.availability.created", row.id, payload.restaurant_id))
    await session.commit()
    await session.refresh(row)
    return row


async def update_menu_price(session, request, principal, price_id, payload: PriceUpdateRequest):
    row = (await session.execute(select(MenuPrice).where(MenuPrice.id == price_id))).scalar_one_or_none()
    if not row or not await _branch(session, principal, row.restaurant_id):
        return None
    if payload.effective_until is not None and payload.effective_until < row.effective_from:
        return None
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, field, value)
    session.add(_audit(request, principal, "menu.price.updated", price_id, row.restaurant_id))
    await session.commit()
    await session.refresh(row)
    return row


async def update_menu_availability(session, request, principal, availability_id, payload: AvailabilityUpdateRequest):
    row = (await session.execute(select(MenuItemAvailability).where(MenuItemAvailability.id == availability_id))).scalar_one_or_none()
    if not row or not await _branch(session, principal, row.restaurant_id):
        return None
    if payload.effective_until is not None and payload.effective_until < row.effective_from:
        return None
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, field, value)
    session.add(_audit(request, principal, "menu.availability.updated", availability_id, row.restaurant_id))
    await session.commit()
    await session.refresh(row)
    return row


async def create_collection(session, request, principal, payload: CollectionCreateRequest):
    data = payload.model_dump(exclude={"translations"})
    collection = SpecialCollection(**data)
    session.add(collection)
    await session.flush()
    await _replace_translations(session, SpecialCollectionTranslation, "collection_id", collection.id, payload.translations, title_field="title")
    session.add(_audit(request, principal, "special.collection.created", collection.id))
    await session.commit()
    await session.refresh(collection)
    return await _serialize_collection(session, collection)


async def get_collection_detail(session, collection_id: UUID):
    row = (await session.execute(select(SpecialCollection).where(SpecialCollection.id == collection_id))).scalar_one_or_none()
    if row is None:
        return None
    return await _serialize_collection(session, row)


async def update_collection(session, request, principal, collection_id, payload: CollectionUpdateRequest):
    collection = (await session.execute(select(SpecialCollection).where(SpecialCollection.id == collection_id, SpecialCollection.deleted_at.is_(None)))).scalar_one_or_none()
    if not collection:
        return None
    for field, value in payload.model_dump(exclude_unset=True, exclude={"translations"}).items():
        setattr(collection, field, value)
    if payload.translations is not None:
        await _merge_translations(session, SpecialCollectionTranslation, "collection_id", collection_id, payload.translations, title_field="title")
    session.add(_audit(request, principal, "special.collection.updated", collection_id))
    await session.commit()
    await session.refresh(collection)
    return await _serialize_collection(session, collection)


async def list_collections(session, include_deleted=False):
    stmt = select(SpecialCollection).order_by(SpecialCollection.sort_order, SpecialCollection.collection_code)
    if not include_deleted:
        stmt = stmt.where(SpecialCollection.deleted_at.is_(None))
    rows = list((await session.execute(stmt)).scalars().all())
    return await _attach_translations(session, rows, SpecialCollectionTranslation, "collection_id", title_field="title")


async def deactivate_collection(session, request, principal, collection_id):
    result = await session.execute(
        update(SpecialCollection)
        .where(SpecialCollection.id == collection_id, SpecialCollection.deleted_at.is_(None))
        .values(is_active=False, deleted_at=datetime.now(timezone.utc))
        .returning(SpecialCollection.id)
    )
    if not result.first():
        return False
    session.add(_audit(request, principal, "special.collection.deactivated", collection_id))
    await session.commit()
    return True


async def restore_collection(session, request, principal, collection_id):
    row = (await session.execute(select(SpecialCollection).where(SpecialCollection.id == collection_id))).scalar_one_or_none()
    if not row:
        return None
    row.deleted_at = None
    row.is_active = True
    session.add(_audit(request, principal, "special.collection.restored", collection_id))
    await session.commit()
    await session.refresh(row)
    return await _serialize_collection(session, row)


async def delete_collection_permanently(session, request, principal, collection_id):
    row = (await session.execute(select(SpecialCollection).where(SpecialCollection.id == collection_id))).scalar_one_or_none()
    if not row:
        return False
    item_ids = list(
        (await session.execute(select(SpecialItem.id).where(SpecialItem.collection_id == collection_id))).scalars().all()
    )
    if item_ids:
        await session.execute(delete(SpecialItemPrice).where(SpecialItemPrice.special_item_id.in_(item_ids)))
        await session.execute(delete(SpecialItemAvailability).where(SpecialItemAvailability.special_item_id.in_(item_ids)))
        await session.execute(delete(SpecialItemTranslation).where(SpecialItemTranslation.special_item_id.in_(item_ids)))
        await session.execute(delete(SpecialItem).where(SpecialItem.id.in_(item_ids)))
    await session.execute(delete(SpecialCollectionTranslation).where(SpecialCollectionTranslation.collection_id == collection_id))
    await session.execute(delete(SpecialCollection).where(SpecialCollection.id == collection_id))
    session.add(_audit(request, principal, "special.collection.deleted_permanent", collection_id))
    await session.commit()
    return True


async def create_special_item(session, request, principal, payload: SpecialItemCreateRequest):
    if (await session.execute(select(SpecialCollection.id).where(SpecialCollection.id == payload.collection_id, SpecialCollection.deleted_at.is_(None)))).first() is None:
        return None
    data = payload.model_dump(exclude={"translations"})
    data["image_url"] = str(data["image_url"]) if data.get("image_url") else None
    item = SpecialItem(**data)
    session.add(item)
    await session.flush()
    await _replace_translations(session, SpecialItemTranslation, "special_item_id", item.id, payload.translations)
    session.add(_audit(request, principal, "special.item.created", item.id))
    await session.commit()
    await session.refresh(item)
    return await _serialize_special_item(session, item)


async def get_special_item_detail(session, item_id: UUID):
    row = (await session.execute(select(SpecialItem).where(SpecialItem.id == item_id))).scalar_one_or_none()
    if row is None:
        return None
    return await _serialize_special_item(session, row)


async def update_special_item(session, request, principal, item_id, payload: SpecialItemUpdateRequest):
    item = (await session.execute(select(SpecialItem).where(SpecialItem.id == item_id, SpecialItem.deleted_at.is_(None)))).scalar_one_or_none()
    if not item:
        return None
    values = payload.model_dump(exclude_unset=True, exclude={"translations"})
    if "collection_id" in values and (await session.execute(select(SpecialCollection.id).where(SpecialCollection.id == values["collection_id"], SpecialCollection.deleted_at.is_(None)))).first() is None:
        return None
    if "image_url" in values and values["image_url"] is not None:
        values["image_url"] = str(values["image_url"])
    for field, value in values.items():
        setattr(item, field, value)
    if payload.translations is not None:
        await _merge_translations(session, SpecialItemTranslation, "special_item_id", item_id, payload.translations)
    session.add(_audit(request, principal, "special.item.updated", item_id))
    await session.commit()
    await session.refresh(item)
    return await _serialize_special_item(session, item)


async def list_special_items(session, collection_id=None, include_deleted=False):
    stmt = select(SpecialItem).order_by(SpecialItem.sort_order, SpecialItem.item_code)
    if not include_deleted:
        stmt = stmt.where(SpecialItem.deleted_at.is_(None))
    if collection_id:
        stmt = stmt.where(SpecialItem.collection_id == collection_id)
    rows = list((await session.execute(stmt)).scalars().all())
    return await _attach_translations(session, rows, SpecialItemTranslation, "special_item_id")


async def deactivate_special_item(session, request, principal, item_id):
    result = await session.execute(
        update(SpecialItem)
        .where(SpecialItem.id == item_id, SpecialItem.deleted_at.is_(None))
        .values(availability_status="discontinued", deleted_at=datetime.now(timezone.utc))
        .returning(SpecialItem.id)
    )
    if not result.first():
        return False
    session.add(_audit(request, principal, "special.item.deactivated", item_id))
    await session.commit()
    return True


async def restore_special_item(session, request, principal, item_id):
    row = (await session.execute(select(SpecialItem).where(SpecialItem.id == item_id))).scalar_one_or_none()
    if not row:
        return None
    row.deleted_at = None
    row.availability_status = "available"
    session.add(_audit(request, principal, "special.item.restored", item_id))
    await session.commit()
    await session.refresh(row)
    return await _serialize_special_item(session, row)


async def delete_special_item_permanently(session, request, principal, item_id):
    row = (await session.execute(select(SpecialItem).where(SpecialItem.id == item_id))).scalar_one_or_none()
    if not row:
        return False
    await session.execute(delete(SpecialItemPrice).where(SpecialItemPrice.special_item_id == item_id))
    await session.execute(delete(SpecialItemAvailability).where(SpecialItemAvailability.special_item_id == item_id))
    await session.execute(delete(SpecialItemTranslation).where(SpecialItemTranslation.special_item_id == item_id))
    await session.execute(delete(SpecialItem).where(SpecialItem.id == item_id))
    session.add(_audit(request, principal, "special.item.deleted_permanent", item_id))
    await session.commit()
    return True


async def list_special_prices(session, principal: AdminPrincipal, item_id: UUID, restaurant_id: UUID | None = None):
    if restaurant_id is not None and not await _branch(session, principal, restaurant_id):
        return None
    stmt = select(SpecialItemPrice).where(
        SpecialItemPrice.special_item_id == item_id,
        SpecialItemPrice.restaurant_id.in_(await _scoped_restaurant_ids(session, principal)),
    ).order_by(SpecialItemPrice.effective_from.desc(), SpecialItemPrice.id.desc())
    if restaurant_id is not None:
        stmt = stmt.where(SpecialItemPrice.restaurant_id == restaurant_id)
    return list((await session.execute(stmt)).scalars().all())


async def list_special_availability(session, principal: AdminPrincipal, item_id: UUID, restaurant_id: UUID | None = None):
    if restaurant_id is not None and not await _branch(session, principal, restaurant_id):
        return None
    stmt = select(SpecialItemAvailability).where(
        SpecialItemAvailability.special_item_id == item_id,
        SpecialItemAvailability.restaurant_id.in_(await _scoped_restaurant_ids(session, principal)),
    ).order_by(SpecialItemAvailability.effective_from.desc(), SpecialItemAvailability.id.desc())
    if restaurant_id is not None:
        stmt = stmt.where(SpecialItemAvailability.restaurant_id == restaurant_id)
    return list((await session.execute(stmt)).scalars().all())


async def create_special_price(session, request, principal, item_id, payload: PriceInput):
    if not await _branch(session, principal, payload.restaurant_id):
        return None
    if (await session.execute(select(SpecialItem.id).where(SpecialItem.id == item_id, SpecialItem.deleted_at.is_(None)))).first() is None:
        return None
    currency = (await session.execute(select(Restaurant.currency_code).where(Restaurant.id == payload.restaurant_id, Restaurant.is_active.is_(True), Restaurant.deleted_at.is_(None)))).scalar_one_or_none()
    if currency is None:
        return None
    row = SpecialItemPrice(special_item_id=item_id, restaurant_id=payload.restaurant_id, currency_code=currency, price=payload.price, effective_from=payload.effective_from, effective_until=payload.effective_until, is_active=payload.is_active)
    session.add(row)
    await session.flush()
    session.add(_audit(request, principal, "special.price.created", row.id, payload.restaurant_id))
    await session.commit()
    await session.refresh(row)
    return row


async def create_special_availability(session, request, principal, item_id, payload: AvailabilityInput):
    if not await _branch(session, principal, payload.restaurant_id):
        return None
    if (await session.execute(select(SpecialItem.id).where(SpecialItem.id == item_id, SpecialItem.deleted_at.is_(None)))).first() is None:
        return None
    row = SpecialItemAvailability(special_item_id=item_id, **payload.model_dump())
    session.add(row)
    await session.flush()
    session.add(_audit(request, principal, "special.availability.created", row.id, payload.restaurant_id))
    await session.commit()
    await session.refresh(row)
    return row


async def update_special_price(session, request, principal, price_id, payload: PriceUpdateRequest):
    row = (await session.execute(select(SpecialItemPrice).where(SpecialItemPrice.id == price_id))).scalar_one_or_none()
    if not row or not await _branch(session, principal, row.restaurant_id):
        return None
    if payload.effective_until is not None and payload.effective_until < row.effective_from:
        return None
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, field, value)
    session.add(_audit(request, principal, "special.price.updated", price_id, row.restaurant_id))
    await session.commit()
    await session.refresh(row)
    return row


async def update_special_availability(session, request, principal, availability_id, payload: AvailabilityUpdateRequest):
    row = (await session.execute(select(SpecialItemAvailability).where(SpecialItemAvailability.id == availability_id))).scalar_one_or_none()
    if not row or not await _branch(session, principal, row.restaurant_id):
        return None
    if payload.effective_until is not None and payload.effective_until < row.effective_from:
        return None
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, field, value)
    session.add(_audit(request, principal, "special.availability.updated", availability_id, row.restaurant_id))
    await session.commit()
    await session.refresh(row)
    return row

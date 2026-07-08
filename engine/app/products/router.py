"""
Product catalog, cart, orders, ratings, and search endpoints.
"""

from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import func, or_

from app.database import get_db
from app.models.tables import (
    Product, Category, CartItem, Order, OrderItem, Rating, SearchHistory, User,
)
from app.auth.dependencies import get_current_user
from app.products import schemas

router = APIRouter(prefix="/products", tags=["Products & Catalog"])


# ---------------------------------------------------------------------------
# Categories (static path -- must be declared before /{product_id})
# ---------------------------------------------------------------------------

@router.get("/categories", response_model=list[schemas.CategoryResponse])
def list_categories(db: Session = Depends(get_db)):
    """List all product categories."""
    return db.query(Category).order_by(Category.name).all()


# ---------------------------------------------------------------------------
# Search (static path -- must be declared before /{product_id})
# ---------------------------------------------------------------------------

@router.get("/search/query", response_model=schemas.ProductListResponse)
def search_products(
    q: str = Query(..., min_length=1),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Full-text product search with history logging."""
    search_term = f"%{q}%"
    query = db.query(Product).filter(
        Product.is_active == True,  # noqa: E712
        or_(
            Product.name.ilike(search_term),
            Product.description.ilike(search_term),
            Product.brand.ilike(search_term),
        ),
    )

    total = query.count()
    products = query.offset((page - 1) * page_size).limit(page_size).all()

    # Log search
    history = SearchHistory(
        user_id=current_user.id,
        query=q,
        results_count=total,
    )
    db.add(history)
    db.commit()

    result = []
    for p in products:
        cat_name = p.category.name if p.category else None
        result.append(schemas.ProductResponse(
            id=p.id, name=p.name, description=p.description,
            price=float(p.price), brand=p.brand, category_id=p.category_id,
            category_name=cat_name, image_url=p.image_url,
            stock_quantity=p.stock_quantity, avg_rating=p.avg_rating or 0.0,
            rating_count=p.rating_count or 0, created_at=p.created_at,
        ))

    return schemas.ProductListResponse(products=result, total=total, page=page, page_size=page_size)


# ---------------------------------------------------------------------------
# Cart (static paths -- must be declared before /{product_id})
# ---------------------------------------------------------------------------

@router.post("/cart", response_model=schemas.CartItemResponse, status_code=status.HTTP_201_CREATED)
def add_to_cart(
    payload: schemas.CartItemCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Add a product to the authenticated user's cart."""
    product = db.query(Product).filter(Product.id == payload.product_id, Product.is_active == True).first()  # noqa: E712
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    existing = db.query(CartItem).filter(
        CartItem.user_id == current_user.id,
        CartItem.product_id == payload.product_id,
    ).first()

    if existing:
        existing.quantity += payload.quantity
        db.commit()
        db.refresh(existing)
        item = existing
    else:
        item = CartItem(user_id=current_user.id, product_id=payload.product_id, quantity=payload.quantity)
        db.add(item)
        db.commit()
        db.refresh(item)

    return schemas.CartItemResponse(
        id=item.id, product_id=product.id, product_name=product.name,
        product_price=float(product.price), product_image_url=product.image_url,
        quantity=item.quantity, added_at=item.added_at,
    )


@router.get("/cart", response_model=schemas.CartResponse)
def view_cart(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """View the authenticated user's cart."""
    items = db.query(CartItem).filter(CartItem.user_id == current_user.id).all()
    cart_items = []
    total = 0.0
    for item in items:
        product = item.product
        price = float(product.price)
        subtotal = price * item.quantity
        total += subtotal
        cart_items.append(schemas.CartItemResponse(
            id=item.id, product_id=product.id, product_name=product.name,
            product_price=price, product_image_url=product.image_url,
            quantity=item.quantity, added_at=item.added_at,
        ))
    return schemas.CartResponse(items=cart_items, total_amount=round(total, 2), item_count=len(cart_items))


@router.delete("/cart/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_from_cart(item_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Remove an item from the cart."""
    item = db.query(CartItem).filter(CartItem.id == item_id, CartItem.user_id == current_user.id).first()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")
    db.delete(item)
    db.commit()


# ---------------------------------------------------------------------------
# Orders (static paths -- must be declared before /{product_id})
# ---------------------------------------------------------------------------

@router.post("/orders", response_model=schemas.OrderResponse, status_code=status.HTTP_201_CREATED)
def place_order(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Convert the current cart into an order."""
    cart_items = db.query(CartItem).filter(CartItem.user_id == current_user.id).all()
    if not cart_items:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cart is empty")

    total = Decimal("0.00")
    order_items_data = []
    for item in cart_items:
        product = item.product
        unit_price = product.price
        total += unit_price * item.quantity
        order_items_data.append({
            "product_id": product.id,
            "product_name": product.name,
            "quantity": item.quantity,
            "unit_price": float(unit_price),
        })

    order = Order(user_id=current_user.id, total_amount=total, status="confirmed")
    db.add(order)
    db.flush()

    for oi in order_items_data:
        db.add(OrderItem(
            order_id=order.id,
            product_id=oi["product_id"],
            quantity=oi["quantity"],
            unit_price=oi["unit_price"],
        ))

    # Clear cart
    for item in cart_items:
        db.delete(item)

    db.commit()
    db.refresh(order)

    return schemas.OrderResponse(
        id=order.id, total_amount=float(order.total_amount),
        status=order.status, created_at=order.created_at,
        items=order_items_data,
    )


@router.get("/orders", response_model=list[schemas.OrderResponse])
def list_orders(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """List all orders for the authenticated user."""
    orders = db.query(Order).filter(Order.user_id == current_user.id).order_by(Order.created_at.desc()).all()
    results = []
    for order in orders:
        items_data = [
            {
                "product_id": oi.product_id,
                "product_name": oi.product.name if oi.product else "Unknown",
                "quantity": oi.quantity,
                "unit_price": float(oi.unit_price),
            }
            for oi in order.items
        ]
        results.append(schemas.OrderResponse(
            id=order.id, total_amount=float(order.total_amount),
            status=order.status, created_at=order.created_at, items=items_data,
        ))
    return results


# ---------------------------------------------------------------------------
# Ratings (static path -- must be declared before /{product_id})
# ---------------------------------------------------------------------------

@router.post("/ratings", response_model=schemas.RatingResponse, status_code=status.HTTP_201_CREATED)
def rate_product(
    payload: schemas.RatingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Rate a product (upsert: updates existing rating if one exists)."""
    product = db.query(Product).filter(Product.id == payload.product_id).first()
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    existing = db.query(Rating).filter(
        Rating.user_id == current_user.id,
        Rating.product_id == payload.product_id,
    ).first()

    if existing:
        existing.rating = payload.rating
        existing.review_text = payload.review_text
        db.commit()
        db.refresh(existing)
        rating_obj = existing
    else:
        rating_obj = Rating(
            user_id=current_user.id,
            product_id=payload.product_id,
            rating=payload.rating,
            review_text=payload.review_text,
        )
        db.add(rating_obj)
        db.commit()
        db.refresh(rating_obj)

    # Update product aggregate rating
    agg = db.query(func.avg(Rating.rating), func.count(Rating.id)).filter(
        Rating.product_id == payload.product_id
    ).first()
    product.avg_rating = float(agg[0]) if agg[0] else 0.0
    product.rating_count = agg[1] or 0
    db.commit()

    return rating_obj


# ---------------------------------------------------------------------------
# Products listing and detail
# (dynamic path /{product_id} MUST be last to avoid shadowing static routes)
# ---------------------------------------------------------------------------

@router.get("/", response_model=schemas.ProductListResponse)
def list_products(
    category_id: int = Query(None),
    brand: str = Query(None),
    min_price: float = Query(None, ge=0),
    max_price: float = Query(None, ge=0),
    sort_by: str = Query("created_at", pattern="^(price|avg_rating|created_at|name)$"),
    sort_order: str = Query("desc", pattern="^(asc|desc)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Paginated product listing with filters and sorting."""
    query = db.query(Product).filter(Product.is_active == True)  # noqa: E712

    if category_id:
        query = query.filter(Product.category_id == category_id)
    if brand:
        query = query.filter(Product.brand.ilike(f"%{brand}%"))
    if min_price is not None:
        query = query.filter(Product.price >= min_price)
    if max_price is not None:
        query = query.filter(Product.price <= max_price)

    total = query.count()

    # Sorting
    sort_col = getattr(Product, sort_by, Product.created_at)
    if sort_order == "desc":
        query = query.order_by(sort_col.desc())
    else:
        query = query.order_by(sort_col.asc())

    products = query.offset((page - 1) * page_size).limit(page_size).all()

    # Enrich with category name
    result = []
    for p in products:
        cat_name = None
        if p.category:
            cat_name = p.category.name
        result.append(schemas.ProductResponse(
            id=p.id, name=p.name, description=p.description,
            price=float(p.price), brand=p.brand, category_id=p.category_id,
            category_name=cat_name, image_url=p.image_url,
            stock_quantity=p.stock_quantity, avg_rating=p.avg_rating or 0.0,
            rating_count=p.rating_count or 0, created_at=p.created_at,
        ))

    return schemas.ProductListResponse(products=result, total=total, page=page, page_size=page_size)


@router.get("/{product_id}", response_model=schemas.ProductResponse)
def get_product(product_id: int, db: Session = Depends(get_db)):
    """Get a single product by ID."""
    p = db.query(Product).filter(Product.id == product_id, Product.is_active == True).first()  # noqa: E712
    if not p:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    cat_name = p.category.name if p.category else None
    return schemas.ProductResponse(
        id=p.id, name=p.name, description=p.description,
        price=float(p.price), brand=p.brand, category_id=p.category_id,
        category_name=cat_name, image_url=p.image_url,
        stock_quantity=p.stock_quantity, avg_rating=p.avg_rating or 0.0,
        rating_count=p.rating_count or 0, created_at=p.created_at,
    )

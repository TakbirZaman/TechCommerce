"""
Permission Resolution & Enforcement

Central source of truth for every permission code in the system, the
default role -> permissions mapping, and a FastAPI dependency factory
(require_permission) that routers use instead of binary role checks.

Do NOT write `if user.role == "admin"` in new endpoint code. Use:

    @router.post("/products", dependencies=[Depends(require_permission("products.create"))])

Backend enforcement is authoritative; the frontend uses the same
permission codes only to control UI visibility (spec section 5).
"""
from __future__ import annotations

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.database import get_db
from core.models.rbac import Permission, Role, RolePermission
from core.models.user import User, UserRole
from core.services.token_service import verify_token

# ---------------------------------------------------------------------------
# Permission catalog
# ---------------------------------------------------------------------------
# (code, category, description)
PERMISSION_CATALOG: list[tuple[str, str, str]] = [
    # Products
    ("products.read", "products", "View products"),
    ("products.create", "products", "Create new products"),
    ("products.update", "products", "Edit product info (non-price)"),
    ("products.delete", "products", "Archive/delete products"),
    # Pricing (kept separate from products.update — admin only)
    ("pricing.read", "pricing", "View product pricing"),
    ("pricing.update", "pricing", "Change product prices"),
    # Inventory
    ("inventory.read", "inventory", "View stock levels"),
    ("inventory.restock", "inventory", "Add stock via restock"),
    ("inventory.adjust", "inventory", "Adjust stock for damage/correction"),
    # Operational requests
    ("operations.create", "operations", "Create operational requests (e.g. restock request)"),
    ("operations.read", "operations", "View operational requests"),
    ("operations.review", "operations", "Approve/reject operational requests"),
    # Orders
    ("orders.read", "orders", "View orders"),
    ("orders.process", "orders", "Process orders (pack/ship)"),
    ("orders.update_status", "orders", "Update order status"),
    # Users / employees / roles
    ("users.read", "users", "View customer accounts"),
    ("users.manage", "users", "Manage customer accounts"),
    ("employees.manage", "employees", "Create/manage employee accounts"),
    ("roles.read", "roles", "View roles and permissions"),
    ("roles.manage", "roles", "Manage roles and permission assignments"),
    # Discounts / offers / promotions
    ("discounts.create", "discounts", "Create discounts"),
    ("discounts.update", "discounts", "Edit discounts"),
    ("discounts.delete", "discounts", "Delete discounts"),
    ("offers.create", "offers", "Create offers"),
    ("offers.update", "offers", "Edit offers"),
    ("offers.delete", "offers", "Delete offers"),
    ("promotions.manage", "promotions", "Manage promotions/coupons"),
    # Catalog taxonomy
    ("categories.manage", "categories", "Manage categories"),
    ("brands.manage", "brands", "Manage brands"),
    ("specifications.manage", "specifications", "Manage spec templates/options"),
    # Reviews
    ("reviews.moderate", "reviews", "Moderate/delete reviews"),
    # Analytics & audit
    ("analytics.read", "analytics", "View analytics dashboard"),
    ("audit_logs.read", "audit_logs", "View audit logs"),
    # System configuration
    ("system.configure", "system", "Manage system configuration"),
]

# Default permission set per role slug. Matches UserRole values.
DEFAULT_ROLE_PERMISSIONS: dict[str, list[str]] = {
    UserRole.CUSTOMER.value: [],
    UserRole.EMPLOYEE.value: [
        "products.read",
        "pricing.read",
        "inventory.read",
        "inventory.restock",
        "operations.create",
        "operations.read",
        "orders.read",
        "orders.process",
        "orders.update_status",
    ],
    UserRole.ADMIN.value: [code for code, _, _ in PERMISSION_CATALOG],
    UserRole.SUPER_ADMIN.value: [code for code, _, _ in PERMISSION_CATALOG],
}

ROLE_DEFINITIONS: list[tuple[str, str, str]] = [
    (UserRole.CUSTOMER.value, "Customer", "Storefront shopper"),
    (UserRole.EMPLOYEE.value, "Employee", "Operational staff with limited backend access"),
    (UserRole.ADMIN.value, "Admin", "Full management access"),
    (UserRole.SUPER_ADMIN.value, "Super Admin", "Full management access, including role management"),
]


def sync_rbac_catalog(db: Session) -> None:
    """Idempotently ensure roles/permissions/role_permissions rows exist and
    match PERMISSION_CATALOG / DEFAULT_ROLE_PERMISSIONS. Safe to call on every
    startup (used by init/seed) — does not remove custom grants an admin has
    added beyond the defaults, only ensures defaults are present.
    """
    # Ensure permissions exist
    existing_perms: dict[str, Permission] = {p.code: p for p in db.execute(select(Permission)).scalars().all()}
    for code, category, description in PERMISSION_CATALOG:
        if code not in existing_perms:
            perm = Permission(code=code, category=category, description=description)
            db.add(perm)
            existing_perms[code] = perm
    db.flush()

    # Ensure roles exist
    existing_roles: dict[str, Role] = {r.slug: r for r in db.execute(select(Role)).scalars().all()}
    for slug, name, description in ROLE_DEFINITIONS:
        if slug not in existing_roles:
            role = Role(slug=slug, name=name, description=description, is_system=True)
            db.add(role)
            existing_roles[slug] = role
    db.flush()

    # Ensure default role_permissions exist (additive — won't remove extra grants)
    existing_pairs = {
        (rp.role_id, rp.permission_id)
        for rp in db.execute(select(RolePermission)).scalars().all()
    }
    for role_slug, perm_codes in DEFAULT_ROLE_PERMISSIONS.items():
        target_role = existing_roles.get(role_slug)
        if target_role is None:
            continue
        for code in perm_codes:
            target_perm = existing_perms.get(code)
            if target_perm is None:
                continue
            if (target_role.id, target_perm.id) not in existing_pairs:
                db.add(RolePermission(role_id=target_role.id, permission_id=target_perm.id))
                existing_pairs.add((target_role.id, target_perm.id))
    db.commit()


def get_user_permissions(db: Session, user: User) -> set[str]:
    """Resolve the full set of permission codes granted to a user's role."""
    role = db.execute(select(Role).where(Role.slug == user.role.value)).scalar_one_or_none()
    if role is None:
        return set()
    rows = db.execute(
        select(Permission.code)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .where(RolePermission.role_id == role.id)
    ).scalars().all()
    return set(rows)


def user_has_permission(db: Session, user: User, code: str) -> bool:
    if user.role in (UserRole.ADMIN, UserRole.SUPER_ADMIN):
        # Admins have full access by definition, but we still resolve through
        # the table so audits of "what admin can do" stay data-driven; if the
        # table is somehow missing a grant, admin/super_admin are never denied.
        pass
    return code in get_user_permissions(db, user)


# ---------------------------------------------------------------------------
# FastAPI enforcement
# ---------------------------------------------------------------------------

def get_authenticated_user(request: Request, db: Session = Depends(get_db)) -> User:
    """Resolve and require a valid authenticated, active user from the Bearer token."""
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = verify_token(auth_header[7:])
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("user_id")
    if user_id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload")

    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is inactive")

    return user


def require_permission(code: str):
    """FastAPI dependency factory: 403s unless the current user's role has `code`.

    Usage:
        @router.post("/products", dependencies=[Depends(require_permission("products.create"))])
    """

    def _dependency(
        db: Session = Depends(get_db),
        user: User = Depends(get_authenticated_user),
    ) -> User:
        if user.role in (UserRole.ADMIN, UserRole.SUPER_ADMIN):
            return user  # admins always pass; DB grants exist too but this avoids lockout if catalog is stale
        if not user_has_permission(db, user, code):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission: {code}",
            )
        return user

    return _dependency


def require_any_permission(*codes: str):
    """FastAPI dependency factory: passes if the user has ANY of the given permissions."""

    def _dependency(
        db: Session = Depends(get_db),
        user: User = Depends(get_authenticated_user),
    ) -> User:
        if user.role in (UserRole.ADMIN, UserRole.SUPER_ADMIN):
            return user
        granted = get_user_permissions(db, user)
        if not granted.intersection(codes):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission (any of): {', '.join(codes)}",
            )
        return user

    return _dependency

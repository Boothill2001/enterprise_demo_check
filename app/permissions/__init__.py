"""
Permissions Package — RBAC + permission checking.

Import shortcuts cho code khác:
    from app.permissions import check_permission, ROLE_PERMISSIONS
"""

from app.permissions.roles import ROLE_PERMISSIONS, MOCK_USERS  # noqa: F401
from app.permissions.checker import check_permission, PermissionResult  # noqa: F401

from dataclasses import dataclass
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import get_settings

security = HTTPBearer(auto_error=False)


@dataclass
class CurrentUser:
    user_id: str
    email: str
    roles: list[str]

    @property
    def is_admin(self) -> bool:
        return "admin" in self.roles


def _dev_user_from_header(credentials: Optional[HTTPAuthorizationCredentials]) -> CurrentUser:
    """MVP dev auth: Bearer <user_id> or Bearer <user_id>:<role1,role2>."""
    if credentials and credentials.credentials:
        token = credentials.credentials
        if ":" in token:
            user_id, roles_str = token.split(":", 1)
            roles = [r.strip() for r in roles_str.split(",") if r.strip()]
        else:
            user_id = token
            roles = ["employee"]
        return CurrentUser(user_id=user_id, email=f"{user_id}@dev.local", roles=roles)
    return CurrentUser(user_id="demo-user", email="demo-user@dev.local", roles=["employee", "admin"])


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> CurrentUser:
    settings = get_settings()
    if not settings.auth_enabled:
        return _dev_user_from_header(credentials)
    if not credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    # Azure AD JWT validation would go here for production
    return _dev_user_from_header(credentials)


async def require_admin(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if not user.is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    return user

from datetime import datetime
from typing import Dict, Optional
from pydantic import BaseModel, Field

# PUBLIC_INTERFACE
class RegisterRequest(BaseModel):
    """Payload to register a new user."""
    username: str = Field(..., description="Unique username")
    password: str = Field(..., description="Password in plain text for MVP")

# PUBLIC_INTERFACE
class LoginRequest(BaseModel):
    """Payload to login a user."""
    username: str = Field(..., description="Username")
    password: str = Field(..., description="Password")

# PUBLIC_INTERFACE
class TokenResponse(BaseModel):
    """Authentication token response."""
    access_token: str = Field(..., description="Session token to be used in Authorization header as 'Bearer <token>'")
    token_type: str = Field(default="bearer", description="Token type, always 'bearer'")

# PUBLIC_INTERFACE
class PostCreateRequest(BaseModel):
    """Payload to create a new post."""
    content: str = Field(..., description="Text content of the post")
    image_url: Optional[str] = Field(None, description="Optional image URL")

# PUBLIC_INTERFACE
class PostPublic(BaseModel):
    """Public representation of a post."""
    id: int = Field(..., description="Post ID")
    author: str = Field(..., description="Username of the author")
    content: str = Field(..., description="Text content")
    image_url: Optional[str] = Field(None, description="Optional image URL")
    created_at: datetime = Field(..., description="Creation timestamp (UTC)")
    likes: int = Field(..., description="Number of likes")
    shares: int = Field(..., description="Number of shares")
    liked_by_me: bool = Field(..., description="Whether the authenticated user liked this post")
    shared_by_me: bool = Field(..., description="Whether the authenticated user shared this post")

# PUBLIC_INTERFACE
class UserPublic(BaseModel):
    """Public view of a user."""
    username: str = Field(..., description="Username")
    is_admin: bool = Field(False, description="Whether the user is an admin")

# PUBLIC_INTERFACE
class LogoutResponse(BaseModel):
    """Response for logout operation."""
    message: str = Field(..., description="Logout status message")


# Simple in-memory "database" types for internal state (not exported)
class _User:
    def __init__(self, username: str, password: str, is_admin: bool = False):
        self.username = username
        self.password = password  # Plain for MVP; replace with proper hashing in production
        self.is_admin = is_admin


class _Post:
    def __init__(self, id_: int, author: str, content: str, image_url: Optional[str] = None):
        self.id = id_
        self.author = author
        self.content = content
        self.image_url = image_url
        self.created_at = datetime.utcnow()
        self.likes: set[str] = set()
        self.shares: set[str] = set()


class _DB:
    """Very small in-memory store for MVP purposes."""
    def __init__(self) -> None:
        self.users: Dict[str, _User] = {}
        self.tokens: Dict[str, str] = {}  # token -> username
        self.posts: Dict[int, _Post] = {}
        self.next_post_id: int = 1

    def create_token(self, username: str) -> str:
        # MVP token generation; replace with proper JWT in production
        token = f"tok_{username}_{int(datetime.utcnow().timestamp()*1000)}"
        self.tokens[token] = username
        return token

    def revoke_token(self, token: str) -> None:
        self.tokens.pop(token, None)


# A module-level singleton to keep data during runtime
db = _DB()

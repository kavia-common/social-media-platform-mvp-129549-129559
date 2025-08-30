from typing import List, Optional
from fastapi import APIRouter, HTTPException, Header, status
from src.api.models import (
    RegisterRequest,
    LoginRequest,
    TokenResponse,
    PostCreateRequest,
    PostPublic,
    UserPublic,
    LogoutResponse,
    db,
    _User,
    _Post,
)

router = APIRouter()


def _get_username_from_authorization(authorization: Optional[str]) -> str:
    """
    Extract username from the Authorization header using in-memory token mapping.
    Expected format: "Bearer <token>".
    """
    if not authorization:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing Authorization header")
    try:
        scheme, token = authorization.split(" ", 1)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Authorization format")
    if scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid auth scheme")
    username = db.tokens.get(token)
    if not username:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    return username


# PUBLIC_INTERFACE
@router.post(
    "/auth/register",
    response_model=UserPublic,
    status_code=201,
    summary="Register a new user",
    tags=["Authentication"],
    responses={
        201: {"description": "User registered successfully"},
        400: {"description": "Username already exists"},
    },
)
def register(payload: RegisterRequest) -> UserPublic:
    """
    Register a new user with username and password.
    Returns the public user info.
    """
    if payload.username in db.users:
        raise HTTPException(status_code=400, detail="Username already exists")
    user = _User(username=payload.username, password=payload.password, is_admin=False)
    db.users[payload.username] = user
    return UserPublic(username=user.username, is_admin=user.is_admin)


# PUBLIC_INTERFACE
@router.post(
    "/auth/login",
    response_model=TokenResponse,
    summary="Login user",
    tags=["Authentication"],
    responses={
        200: {"description": "Login successful; bearer token returned"},
        401: {"description": "Invalid credentials"},
    },
)
def login(payload: LoginRequest) -> TokenResponse:
    """
    Login with username and password.
    Returns a bearer token to be used as Authorization: Bearer <token>.
    """
    user = db.users.get(payload.username)
    if user is None or user.password != payload.password:
        raise HTTPException(status_code=401, detail="Invalid username or password")
    token = db.create_token(user.username)
    return TokenResponse(access_token=token)


# PUBLIC_INTERFACE
@router.post(
    "/auth/logout",
    response_model=LogoutResponse,
    summary="Logout user",
    tags=["Authentication"],
    responses={
        200: {"description": "Token revoked and user logged out"},
        401: {"description": "Invalid or missing token"},
    },
)
def logout(authorization: Optional[str] = Header(default=None)) -> LogoutResponse:
    """
    Logout the user by revoking the provided bearer token.
    """
    # Will raise if invalid
    _ = _get_username_from_authorization(authorization)
    # Now revoke the token
    try:
        token = authorization.split(" ", 1)[1]
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid Authorization header")
    db.revoke_token(token)
    return LogoutResponse(message="Logged out")


# PUBLIC_INTERFACE
@router.get(
    "/users/me",
    response_model=UserPublic,
    summary="Get current user",
    tags=["Users"],
    responses={
        200: {"description": "Current authenticated user info"},
        401: {"description": "Invalid or missing token"},
    },
)
def me(authorization: Optional[str] = Header(default=None)) -> UserPublic:
    """
    Return the public view of the currently authenticated user.
    """
    username = _get_username_from_authorization(authorization)
    user = db.users[username]
    return UserPublic(username=user.username, is_admin=user.is_admin)


# Helpers
def _post_to_public(post: _Post, viewer_username: Optional[str]) -> PostPublic:
    return PostPublic(
        id=post.id,
        author=post.author,
        content=post.content,
        image_url=post.image_url,
        created_at=post.created_at,
        likes=len(post.likes),
        shares=len(post.shares),
        liked_by_me=(viewer_username in post.likes) if viewer_username else False,
        shared_by_me=(viewer_username in post.shares) if viewer_username else False,
    )


# PUBLIC_INTERFACE
@router.get(
    "/posts",
    response_model=List[PostPublic],
    summary="Get feed",
    description="Retrieve the feed containing mock and real posts. If authenticated, liked_by_me and shared_by_me fields reflect current user.",
    tags=["Posts"],
)
def get_feed(authorization: Optional[str] = Header(default=None)) -> List[PostPublic]:
    """
    Returns a list of posts. If an Authorization header is provided and valid,
    fields liked_by_me and shared_by_me are calculated for that user.
    """
    viewer: Optional[str] = None
    if authorization:
        try:
            viewer = _get_username_from_authorization(authorization)
        except HTTPException:
            # If provided but invalid, still return public feed without personalized flags
            viewer = None
    posts_sorted = sorted(db.posts.values(), key=lambda p: p.created_at, reverse=True)
    return [_post_to_public(p, viewer) for p in posts_sorted]


# PUBLIC_INTERFACE
@router.post(
    "/posts",
    response_model=PostPublic,
    status_code=201,
    summary="Create a new post",
    tags=["Posts"],
    responses={
        201: {"description": "Post created"},
        401: {"description": "Unauthorized"},
        422: {"description": "Validation error"},
    },
)
def create_post(payload: PostCreateRequest, authorization: Optional[str] = Header(default=None)) -> PostPublic:
    """
    Create a new post for the authenticated user.
    """
    username = _get_username_from_authorization(authorization)
    post = _Post(
        id_=db.next_post_id,
        author=username,
        content=payload.content,
        image_url=payload.image_url,
    )
    db.posts[db.next_post_id] = post
    db.next_post_id += 1
    return _post_to_public(post, username)


# PUBLIC_INTERFACE
@router.post(
    "/posts/{post_id}/like",
    response_model=PostPublic,
    summary="Like/Unlike a post",
    tags=["Interactions"],
    responses={
        200: {"description": "Post like toggled"},
        401: {"description": "Unauthorized"},
        404: {"description": "Post not found"},
    },
)
def toggle_like(post_id: int, authorization: Optional[str] = Header(default=None)) -> PostPublic:
    """
    Toggle like for the authenticated user on the specified post.
    """
    username = _get_username_from_authorization(authorization)
    post = db.posts.get(post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    if username in post.likes:
        post.likes.remove(username)
    else:
        post.likes.add(username)
    return _post_to_public(post, username)


# PUBLIC_INTERFACE
@router.post(
    "/posts/{post_id}/share",
    response_model=PostPublic,
    summary="Share/Unshare a post",
    tags=["Interactions"],
    responses={
        200: {"description": "Post share toggled"},
        401: {"description": "Unauthorized"},
        404: {"description": "Post not found"},
    },
)
def toggle_share(post_id: int, authorization: Optional[str] = Header(default=None)) -> PostPublic:
    """
    Toggle share for the authenticated user on the specified post.
    """
    username = _get_username_from_authorization(authorization)
    post = db.posts.get(post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    if username in post.shares:
        post.shares.remove(username)
    else:
        post.shares.add(username)
    return _post_to_public(post, username)

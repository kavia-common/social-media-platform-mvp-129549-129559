from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.routes import router
from src.api.models import db, _User, _Post

openapi_tags = [
    {"name": "Authentication", "description": "User registration, login, logout"},
    {"name": "Users", "description": "User profile endpoints"},
    {"name": "Posts", "description": "Feed and post creation"},
    {"name": "Interactions", "description": "Like and share actions"},
]

app = FastAPI(
    title="Social Media Platform MVP API",
    description="FastAPI backend providing authentication, feed, posts, likes, and shares for the MVP.",
    version="0.1.0",
    openapi_tags=openapi_tags,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(router, prefix="/api")

# Backward-compatibility redirects for legacy paths that might be used by frontend
from fastapi.responses import RedirectResponse

@app.post("/login", include_in_schema=False)
def compat_login_root_redirect():
    """
    Redirect legacy POST /login calls to the correct /api/auth/login path.
    This avoids 404s if the frontend is using an older/non-prefixed path.
    """
    return RedirectResponse(url="/api/auth/login", status_code=307)

@app.post("/api/login", include_in_schema=False)
def compat_login_api_redirect():
    """
    Redirect legacy POST /api/login calls to the correct /api/auth/login path.
    """
    return RedirectResponse(url="/api/auth/login", status_code=307)


@app.get("/", summary="Health Check", tags=["Authentication"])
def health_check():
    """Simple health check endpoint."""
    return {"message": "Healthy"}


@app.get(
    "/api/docs/help",
    summary="API Usage Help",
    description="Basic usage information for the API, including Authorization header format.",
    tags=["Authentication"],
)
def api_usage_help():
    """
    Provide quick usage info for clients on how to authenticate and call endpoints.
    """
    return {
        "auth": {
            "login": "POST /api/auth/login",
            "register": "POST /api/auth/register",
            "logout": "POST /api/auth/logout",
            "how": "Send Authorization header as: Bearer <access_token>",
        },
        "posts": {
            "feed": "GET /api/posts",
            "create": "POST /api/posts",
            "like": "POST /api/posts/{post_id}/like",
            "share": "POST /api/posts/{post_id}/share",
        },
    }


def _seed_defaults():
    """
    Ensure default admin user exists and prepare some mock posts on startup.
    Admin credentials: admin / admin
    """
    if "admin" not in db.users:
        db.users["admin"] = _User(username="admin", password="admin", is_admin=True)

    # Add a couple of mock users if not present
    if "demo" not in db.users:
        db.users["demo"] = _User(username="demo", password="demo", is_admin=False)
    if "jane" not in db.users:
        db.users["jane"] = _User(username="jane", password="jane", is_admin=False)

    # Seed mock posts if none exist
    if not db.posts:
        examples = [
            ("admin", "Welcome to the new Social Media MVP! 🚀", None),
            ("demo", "Enjoying a sunny day outside!", "https://images.unsplash.com/photo-1469474968028-56623f02e42e?q=80&w=1200"),
            ("jane", "Coffee time ☕", "https://images.unsplash.com/photo-1509042239860-f550ce710b93?q=80&w=1200"),
        ]
        for author, content, image_url in examples:
            p = _Post(id_=db.next_post_id, author=author, content=content, image_url=image_url)
            db.posts[p.id] = p
            db.next_post_id += 1


# Run seeding at import
_seed_defaults()

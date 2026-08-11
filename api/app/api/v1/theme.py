"""Theme as Core Module (Section 8) — served per-company for multi-tenant support."""
from fastapi import APIRouter

router = APIRouter()

DEFAULT_THEME = {
    "colors": {
        "primary": "#3B82F6",
        "secondary": "#10B981",
        "danger": "#EF4444",
        "warning": "#F59E0B",
        "success": "#10B981",
        "info": "#3B82F6",
        "background": "#FFFFFF",
        "text": "#1F2937",
    },
    "typography": {
        "fontFamily": "Inter, sans-serif",
        "fontSize": 16,
        "lineHeight": 1.5,
        "headingFontFamily": "Inter, sans-serif",
    },
    "spacing": {"baseUnit": 8},
    "darkMode": False,
}


@router.get("/current")
async def get_current_theme():
    """TODO: resolve theme by company_id from token. Returns default for now."""
    return DEFAULT_THEME


@router.put("/current")
async def update_current_theme():
    """TODO: admin-only update, publishes ThemeUpdated event."""
    return {"message": "TODO: implement theme update"}

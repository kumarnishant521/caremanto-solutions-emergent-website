from dotenv import load_dotenv
from pathlib import Path

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

import os
import re
import uuid
import asyncio
import shutil
import mimetypes
import logging
import bcrypt
import jwt
import httpx
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Literal
from fastapi import FastAPI, APIRouter, HTTPException, Request, Response, Depends, UploadFile, File, BackgroundTasks
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.gzip import GZipMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field, EmailStr
import tempfile

from emergent_storage import init_storage, put_object_from_file, get_object_stream, APP_NAME as STORAGE_APP
from whatsapp_notify import notify_new_lead, twilio_configured, TWILIO_WHATSAPP_FROM, STUDIO_WHATSAPP_TO
from security import sanitize_text, sanitize_short, SECURITY_HEADERS, CSP_REPORT_ONLY
from media_transcoder import (
    is_transcodable_image,
    negotiate_image_format,
    maybe_transcoded_bytes,
    resolve_width,
    cached_bytes,
    write_cache,
    transcode_image_bytes,
    _MIME_FOR,
    transcode_video_h265_async,
    ffmpeg_available,
    MEDIA_CACHE_DIR,
)

# ------------------------------------------------------------------ config
MONGO_URL = os.environ['MONGO_URL']
DB_NAME = os.environ['DB_NAME']
JWT_SECRET = os.environ['JWT_SECRET']
ADMIN_EMAIL = os.environ.get('ADMIN_EMAIL', 'admin@caremanto.com')
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', 'Caremanto@2026')
EMERGENT_EMAIL_KEY = os.environ.get('EMERGENT_EMAIL_KEY', '')
EMAIL_FROM_NAME = os.environ.get('EMAIL_FROM_NAME', 'Caremanto Solutions')
STUDIO_NOTIFICATION_EMAIL = os.environ.get('STUDIO_NOTIFICATION_EMAIL', 'info@caremanto.solutions')
EMAIL_BASE_URL = "https://integrations.emergentagent.com"
JWT_ALG = "HS256"

client = AsyncIOMotorClient(MONGO_URL)
db = client[DB_NAME]

app = FastAPI(title="Caremanto Solutions API")
api = APIRouter(prefix="/api")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("caremanto")

# ------------------------------------------------------------------ helpers
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())

def create_access_token(user_id: str, email: str) -> str:
    payload = {
        "sub": user_id, "email": email, "type": "access",
        "exp": datetime.now(timezone.utc) + timedelta(hours=8),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALG)

async def get_current_admin(request: Request) -> dict:
    token = request.cookies.get("access_token")
    if not token:
        auth = request.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            token = auth[7:]
    if not token:
        raise HTTPException(401, "Not authenticated")
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALG])
        if payload.get("type") != "access":
            raise HTTPException(401, "Invalid token type")
        user = await db.users.find_one({"id": payload["sub"]}, {"_id": 0, "password_hash": 0})
        if not user or user.get("role") != "admin":
            raise HTTPException(401, "Admin not found")
        return user
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, "Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Invalid token")

# ------------------------------------------------------------------ models
CategoryLit = Literal["interiors", "restoration"]

class ProjectIn(BaseModel):
    title: str
    category: CategoryLit
    subcategory: str
    location: Optional[str] = ""
    year: Optional[str] = ""
    story: Optional[str] = ""
    cover_image: str
    images: List[str] = Field(default_factory=list)
    before_images: List[str] = Field(default_factory=list)  # transformation "before" set
    after_images: List[str] = Field(default_factory=list)   # transformation "after" set
    # Magazine-feature story: ordered blocks edited in admin.
    # Block shapes: {type:"paragraph", text, drop_cap?} | {type:"image", image, side, caption, kind}
    # | {type:"pullquote", text} | {type:"feature", image, caption} | {type:"pair", image, image2, caption, caption2, kind}
    story_blocks: List[dict] = Field(default_factory=list)
    featured: bool = False
    is_sample: bool = False

class Project(ProjectIn):
    id: str
    created_at: str
    updated_at: str

class LeadIn(BaseModel):
    name: str
    email: EmailStr
    phone: Optional[str] = ""
    project_type: Optional[str] = ""      # legacy field, kept for older payloads
    service_type: Optional[str] = ""      # new — "interiors" | "restoration"
    pincode: Optional[str] = ""
    budget: Optional[str] = ""
    message: Optional[str] = ""

class Lead(LeadIn):
    id: str
    customer_uid: str = ""
    status: str = "new"
    created_at: str

class LoginIn(BaseModel):
    email: str
    password: str

class GalleryPhotoIn(BaseModel):
    title: Optional[str] = ""
    description: Optional[str] = ""
    practice: Optional[str] = "interiors"   # "interiors" | "restoration"
    category: str
    subcategory: Optional[str] = ""
    image: str
    is_sample: bool = False
    featured_home: bool = False             # scrolling home bento
    featured_portfolio: bool = False        # /works portfolio page
    is_cover: bool = False                  # cover card for its (category, subcategory)
    # Admin-editable SEO alt text. Empty/None → auto-generated on create/update
    # by generate_alt_text() below. NEVER overwritten if the admin has
    # populated it explicitly (see create_photo / update_photo).
    alt_text: Optional[str] = ""

class GalleryPhoto(GalleryPhotoIn):
    id: str
    created_at: str
    home_order: Optional[int] = None      # position on the homepage bento (admin-set)
    folder_order: Optional[int] = None    # position inside its folder (Smart Layout)

class TaxonomyIn(BaseModel):
    categories: List[str]
    subcategories: dict

class VideoIn(BaseModel):
    title: Optional[str] = ""
    description: Optional[str] = ""
    url: str                       # video file URL (uploaded) or embed URL
    poster: Optional[str] = ""     # thumbnail image URL
    featured_home: bool = False

class Video(VideoIn):
    id: str
    created_at: str

# ------------------------------------------------------------------ email
async def send_notification_email(subject: str, html: str, reply_to: Optional[str] = None):
    if not EMERGENT_EMAIL_KEY:
        logger.warning("EMERGENT_EMAIL_KEY missing — skipping email")
        return None
    payload = {
        "to": [STUDIO_NOTIFICATION_EMAIL],
        "subject": subject,
        "html": html,
        "from_name": EMAIL_FROM_NAME,
    }
    if reply_to:
        payload["contact_email"] = reply_to
    try:
        async with httpx.AsyncClient(timeout=30) as c:
            r = await c.post(
                f"{EMAIL_BASE_URL}/api/v1/email/send",
                headers={"X-Email-Key": EMERGENT_EMAIL_KEY},
                json=payload,
            )
        r.raise_for_status()
        return r.json().get("id")
    except Exception as e:
        logger.error(f"Email send failed: {e}")
        return None

def lead_email_html(lead: dict) -> str:
    return f"""
    <table width="100%" cellpadding="0" cellspacing="0" style="font-family:Georgia,serif;background:#0A0B0E;color:#F4F3ED;padding:40px 0;">
      <tr><td align="center">
        <table width="560" cellpadding="0" cellspacing="0" style="background:#14151A;border:1px solid rgba(255,255,255,0.08);">
          <tr><td style="padding:32px 32px 8px;">
            <div style="font-size:11px;letter-spacing:3px;color:#C8A97E;text-transform:uppercase;">Caremanto Solutions</div>
            <h1 style="font-size:28px;margin:8px 0 24px;font-weight:400;">New Consultation Request</h1>
          </td></tr>
          <tr><td style="padding:0 32px 24px;color:#F4F3ED;">
            <p style="margin:0 0 6px;color:#A1A1AA;font-size:12px;text-transform:uppercase;letter-spacing:1.5px;">Name</p>
            <p style="margin:0 0 18px;font-size:16px;">{lead['name']}</p>
            <p style="margin:0 0 6px;color:#A1A1AA;font-size:12px;text-transform:uppercase;letter-spacing:1.5px;">Email</p>
            <p style="margin:0 0 18px;font-size:16px;">{lead['email']}</p>
            <p style="margin:0 0 6px;color:#A1A1AA;font-size:12px;text-transform:uppercase;letter-spacing:1.5px;">Phone</p>
            <p style="margin:0 0 18px;font-size:16px;">{lead.get('phone') or '—'}</p>
            <p style="margin:0 0 6px;color:#A1A1AA;font-size:12px;text-transform:uppercase;letter-spacing:1.5px;">Project Type</p>
            <p style="margin:0 0 18px;font-size:16px;">{lead['project_type']}</p>
            <p style="margin:0 0 6px;color:#A1A1AA;font-size:12px;text-transform:uppercase;letter-spacing:1.5px;">Budget</p>
            <p style="margin:0 0 18px;font-size:16px;">{lead.get('budget') or '—'}</p>
            <p style="margin:0 0 6px;color:#A1A1AA;font-size:12px;text-transform:uppercase;letter-spacing:1.5px;">Message</p>
            <p style="margin:0 0 18px;font-size:16px;line-height:1.6;">{lead['message']}</p>
          </td></tr>
          <tr><td style="padding:24px 32px;border-top:1px solid rgba(255,255,255,0.08);color:#A1A1AA;font-size:12px;">
            Received {lead['created_at']}
          </td></tr>
        </table>
      </td></tr>
    </table>
    """

# ------------------------------------------------------------------ routes: auth
@api.post("/auth/login")
async def login(body: LoginIn, response: Response):
    ident = body.email.lower().strip()
    # The "email" field accepts either an email address or a plain admin ID
    # (e.g. "nish_caremanto"); we look up whichever the studio used.
    user = await db.users.find_one({"email": ident}) or \
           await db.users.find_one({"username": ident})
    if not user or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(401, "Invalid credentials")
    email = user["email"]
    token = create_access_token(user["id"], email)
    response.set_cookie("access_token", token, httponly=True, secure=False,
                        samesite="lax", max_age=8 * 3600, path="/")
    return {"id": user["id"], "email": email, "username": user.get("username"), "name": user.get("name"), "role": user.get("role"), "token": token}

@api.post("/auth/passless-login")
async def passless_login(response: Response):
    """Temporary password-free admin entry — signs in the seeded admin account.
    Intended for the studio's own quick access; can be removed once real auth flow is required.
    """
    user = await db.users.find_one({"email": ADMIN_EMAIL.lower()})
    if not user:
        raise HTTPException(500, "Admin account not seeded")
    token = create_access_token(user["id"], user["email"])
    response.set_cookie("access_token", token, httponly=True, secure=False,
                        samesite="lax", max_age=8 * 3600, path="/")
    return {"id": user["id"], "email": user["email"], "username": user.get("username"), "name": user.get("name"), "role": user.get("role"), "token": token}

class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str

@api.post("/auth/change-password")
async def change_password(body: ChangePasswordIn, admin=Depends(get_current_admin)):
    user = await db.users.find_one({"id": admin["id"]})
    if not user or not verify_password(body.current_password, user["password_hash"]):
        raise HTTPException(400, "Current password is incorrect")
    if len(body.new_password) < 6:
        raise HTTPException(400, "New password must be at least 6 characters")
    await db.users.update_one({"id": admin["id"]}, {"$set": {"password_hash": hash_password(body.new_password)}})
    return {"ok": True}

@api.post("/auth/logout")
async def logout(response: Response, _admin=Depends(get_current_admin)):
    response.delete_cookie("access_token", path="/")
    return {"ok": True}

@api.get("/auth/me")
async def me(admin=Depends(get_current_admin)):
    return admin

# ------------------------------------------------------------------ routes: projects (public read)
@api.get("/projects", response_model=List[Project])
async def list_projects(category: Optional[CategoryLit] = None):
    q: dict = {}
    if category:
        q["category"] = category
    docs = await db.projects.find(q, {"_id": 0}).sort("created_at", -1).to_list(500)
    return docs

@api.get("/projects/{pid}", response_model=Project)
async def get_project(pid: str):
    doc = await db.projects.find_one({"id": pid}, {"_id": 0})
    if not doc:
        raise HTTPException(404, "Not found")
    return doc

# ------------------------------------------------------------------ routes: projects (admin write)
@api.post("/admin/projects", response_model=Project)
async def create_project(body: ProjectIn, _admin=Depends(get_current_admin)):
    now = datetime.now(timezone.utc).isoformat()
    doc = {**body.model_dump(), "id": str(uuid.uuid4()), "created_at": now, "updated_at": now}
    await db.projects.insert_one(doc)
    doc.pop("_id", None)
    return doc

@api.put("/admin/projects/{pid}", response_model=Project)
async def update_project(pid: str, body: ProjectIn, _admin=Depends(get_current_admin)):
    now = datetime.now(timezone.utc).isoformat()
    update = {**body.model_dump(), "updated_at": now}
    res = await db.projects.find_one_and_update(
        {"id": pid}, {"$set": update},
        return_document=True, projection={"_id": 0},
    )
    if not res:
        raise HTTPException(404, "Not found")
    return res

@api.delete("/admin/projects/{pid}")
async def delete_project(pid: str, _admin=Depends(get_current_admin)):
    res = await db.projects.delete_one({"id": pid})
    if not res.deleted_count:
        raise HTTPException(404, "Not found")
    return {"ok": True}

# ------------------------------------------------------------------ routes: leads
@api.post("/leads", response_model=Lead)
async def create_lead(body: LeadIn):
    now = datetime.now(timezone.utc).isoformat()
    # Generate a stable, brand-prefixed Customer UID (e.g. "CS-20260717-8F3A2C")
    seq = uuid.uuid4().hex[:6].upper()
    customer_uid = f"CS-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{seq}"
    # ---- XSS hardening -------------------------------------------------
    # Every text field is stripped of HTML, control chars, and length-capped
    # before it ever hits the database. Emails are validated by Pydantic;
    # `EmailStr` already blocks anything unusual.
    payload = body.model_dump()
    payload["name"]         = sanitize_short(payload.get("name"), max_length=120)
    payload["phone"]        = sanitize_short(payload.get("phone"), max_length=32)
    payload["project_type"] = sanitize_short(payload.get("project_type"), max_length=64)
    payload["service_type"] = sanitize_short(payload.get("service_type"), max_length=64)
    payload["pincode"]      = sanitize_short(payload.get("pincode"), max_length=12)
    payload["budget"]       = sanitize_short(payload.get("budget"), max_length=64)
    payload["message"]      = sanitize_text(payload.get("message"), max_length=2000)
    if not payload["name"]:
        raise HTTPException(422, "Name is required.")
    doc = {
        **payload,
        "id": str(uuid.uuid4()),
        "customer_uid": customer_uid,
        "status": "new",
        "created_at": now,
    }
    await db.leads.insert_one(doc)
    doc.pop("_id", None)
    # fire-and-forget email
    try:
        await send_notification_email(
            subject=f"New consultation — {doc['name']} ({customer_uid})",
            html=lead_email_html(doc),
            reply_to=doc["email"],
        )
    except Exception as e:
        logger.error(f"lead email failure: {e}")
    # fire-and-forget WhatsApp — studio alert + client confirmation.
    # Inert (email-only behaviour) until Twilio credentials are set in .env.
    try:
        wa = await notify_new_lead(doc)
        if wa.get("configured"):
            await db.leads.update_one({"id": doc["id"]}, {"$set": {"whatsapp": wa}})
    except Exception as e:
        logger.error(f"lead whatsapp failure: {e}")
    return doc

@api.get("/admin/leads", response_model=List[Lead])
async def list_leads(_admin=Depends(get_current_admin)):
    docs = await db.leads.find({}, {"_id": 0}).sort("created_at", -1).to_list(1000)
    return docs

@api.get("/admin/integrations/twilio")
async def twilio_status(_admin=Depends(get_current_admin)):
    """Lets the admin UI show whether WhatsApp notifications are live."""
    return {
        "configured": twilio_configured(),
        "from": TWILIO_WHATSAPP_FROM,
        "studio_to": STUDIO_WHATSAPP_TO,
    }

@api.patch("/admin/leads/{lid}")
async def update_lead(lid: str, status: str, _admin=Depends(get_current_admin)):
    res = await db.leads.update_one({"id": lid}, {"$set": {"status": status}})
    if not res.matched_count:
        raise HTTPException(404, "Not found")
    return {"ok": True}

@api.delete("/admin/leads/{lid}")
async def delete_lead(lid: str, _admin=Depends(get_current_admin)):
    res = await db.leads.delete_one({"id": lid})
    if not res.deleted_count:
        raise HTTPException(404, "Not found")
    return {"ok": True}

# ------------------------------------------------------------------ routes: gallery
DEFAULT_TAXONOMY = {
    "categories": ["RESIDENTIAL", "COMMERCIAL", "RESTORATION & RENOVATIONS"],
    "subcategories": {
        "RESIDENTIAL": ["Hall & Dining", "Bedrooms", "Bathrooms", "Kitchens", "Balcony / Dry Area / Temple"],
        "COMMERCIAL":  ["Office spaces", "Retail Design", "Hospitality"],
        "RESTORATION & RENOVATIONS": [],   # no sub-folders — direct photo grid
    },
}
# Legacy sub-name → new sub-name — applied once at startup so previously-seeded
# photos still resolve to a folder card in the restructured Gallery page.
SUBCATEGORY_ALIASES = {
    # v1 seed
    "Balcony - Dry Area": "Balcony / Dry Area / Temple",
    "Temple":             "Balcony / Dry Area / Temple",
    "Office Spaces":      "Office spaces",
    "Retail Design":      "Retail Design",
    "Kitchen":            "Kitchens",
    # v2 seed
    "Balcony & Dry area": "Balcony / Dry Area / Temple",
    "Offices":            "Office spaces",
    "Retail":             "Retail Design",
}

@api.get("/gallery/taxonomy")
async def get_taxonomy():
    doc = await db.settings.find_one({"key": "gallery_taxonomy"}, {"_id": 0})
    return (doc or {}).get("value") or DEFAULT_TAXONOMY

@api.put("/admin/gallery/taxonomy")
async def update_taxonomy(body: TaxonomyIn, _admin=Depends(get_current_admin)):
    value = {
        "categories": [s.strip() for s in body.categories if s and s.strip()],
        "subcategories": {
            k.strip(): [x.strip() for x in v if x and x.strip()]
            for k, v in (body.subcategories or {}).items()
            if k and k.strip()
        },
    }
    await db.settings.update_one(
        {"key": "gallery_taxonomy"},
        {"$set": {"key": "gallery_taxonomy", "value": value}},
        upsert=True,
    )
    return value

@api.get("/gallery", response_model=List[GalleryPhoto])
async def list_gallery(category: Optional[str] = None, subcategory: Optional[str] = None,
                       featured_home: Optional[bool] = None,
                       featured_portfolio: Optional[bool] = None,
                       is_cover: Optional[bool] = None):
    q: dict = {}
    if category:            q["category"] = category
    if subcategory:         q["subcategory"] = subcategory
    if featured_home is not None:      q["featured_home"] = featured_home
    if featured_portfolio is not None: q["featured_portfolio"] = featured_portfolio
    if is_cover is not None:           q["is_cover"] = is_cover
    docs = await db.gallery.find(q, {"_id": 0}).sort("created_at", -1).to_list(4000)
    return docs

# Home-page sequence: return only the featured_home photos, in `home_order`
# ascending (fallback to created_at). Keeps the public /home render + admin
# sequence editor in sync.
@api.get("/gallery/home-sequence")
async def home_sequence():
    docs = await db.gallery.find({"featured_home": True}, {"_id": 0}).to_list(500)
    # sort: home_order asc (null last), then created_at
    docs.sort(key=lambda d: (d.get("home_order") is None, d.get("home_order") or 0, d.get("created_at", "")))
    return docs

class HomeOrderIn(BaseModel):
    order: List[str]     # ordered list of photo ids

@api.put("/admin/gallery/home-sequence")
async def set_home_sequence(body: HomeOrderIn, _admin=Depends(get_current_admin)):
    """Persist the exact display order for photos featured on the home page."""
    for idx, pid in enumerate(body.order):
        await db.gallery.update_one({"id": pid}, {"$set": {"home_order": idx, "featured_home": True}})
    return {"ok": True, "count": len(body.order)}

class FolderOrderIn(BaseModel):
    order: List[str]     # ordered list of photo ids inside one folder

@api.put("/admin/gallery/folder-order")
async def set_folder_order(body: FolderOrderIn, _admin=Depends(get_current_admin)):
    """Persist the admin's Smart Grid Layout — a per-folder photo ordering."""
    for idx, pid in enumerate(body.order):
        await db.gallery.update_one({"id": pid}, {"$set": {"folder_order": idx}})
    return {"ok": True, "count": len(body.order)}

@api.post("/admin/gallery", response_model=GalleryPhoto)
async def create_photo(body: GalleryPhotoIn, _admin=Depends(get_current_admin)):
    now = datetime.now(timezone.utc).isoformat()
    doc = {**body.model_dump(), "id": str(uuid.uuid4()), "created_at": now}
    # Auto-generate SEO ALT text if the admin didn't supply one. Manual
    # override is always honoured — we NEVER overwrite a non-empty value.
    if not (doc.get("alt_text") or "").strip():
        doc["alt_text"] = generate_alt_text(
            filename=_photo_filename_from_url(doc.get("image", "")),
            category=doc.get("category", ""),
            subcategory=doc.get("subcategory", ""),
            title=doc.get("title", ""),
        )
    await db.gallery.insert_one(doc)
    doc.pop("_id", None)
    return doc

@api.put("/admin/gallery/{pid}", response_model=GalleryPhoto)
async def update_photo(pid: str, body: GalleryPhotoIn, _admin=Depends(get_current_admin)):
    payload = body.model_dump()
    # Regenerate ALT text only when: (a) the admin sent an empty string
    # (which we read as "reset / regenerate"), AND (b) the current stored
    # record also has an empty value — this avoids clobbering a manual
    # override on a routine edit that didn't touch the alt field.
    if not (payload.get("alt_text") or "").strip():
        existing = await db.gallery.find_one({"id": pid}, {"alt_text": 1, "_id": 0}) or {}
        if not (existing.get("alt_text") or "").strip():
            payload["alt_text"] = generate_alt_text(
                filename=_photo_filename_from_url(payload.get("image", "")),
                category=payload.get("category", ""),
                subcategory=payload.get("subcategory", ""),
                title=payload.get("title", ""),
            )
        else:
            # Preserve the existing manual override rather than erasing it.
            payload["alt_text"] = existing["alt_text"]
    res = await db.gallery.find_one_and_update(
        {"id": pid}, {"$set": payload},
        return_document=True, projection={"_id": 0},
    )
    if not res:
        raise HTTPException(404, "Not found")
    return res

@api.delete("/admin/gallery/{pid}")
async def delete_photo(pid: str, _admin=Depends(get_current_admin)):
    res = await db.gallery.delete_one({"id": pid})
    if not res.deleted_count:
        raise HTTPException(404, "Not found")
    return {"ok": True}

# ------------------------------------------------------------------ videos
@api.get("/videos", response_model=List[Video])
async def list_videos():
    docs = await db.videos.find({}, {"_id": 0}).sort("created_at", -1).to_list(500)
    return docs

@api.post("/admin/videos", response_model=Video)
async def create_video(body: VideoIn, _admin=Depends(get_current_admin)):
    now = datetime.now(timezone.utc).isoformat()
    doc = {**body.model_dump(), "id": str(uuid.uuid4()), "created_at": now}
    await db.videos.insert_one(doc)
    doc.pop("_id", None)
    return doc

@api.put("/admin/videos/{vid}", response_model=Video)
async def update_video(vid: str, body: VideoIn, _admin=Depends(get_current_admin)):
    res = await db.videos.find_one_and_update(
        {"id": vid}, {"$set": body.model_dump()},
        return_document=True, projection={"_id": 0},
    )
    if not res:
        raise HTTPException(404, "Not found")
    return res

@api.delete("/admin/videos/{vid}")
async def delete_video(vid: str, _admin=Depends(get_current_admin)):
    res = await db.videos.delete_one({"id": vid})
    if not res.deleted_count:
        raise HTTPException(404, "Not found")
    return {"ok": True}

# ------------------------------------------------------------------ section covers
DEFAULT_MARQUEE = ["INTERIORS", "RESTORATION", "REDEFINING SPACES", "SERVICES"]
DEFAULT_COVERS = {
    "interiors_cover":   "https://design-restore-pro.preview.emergentagent.com/api/uploads/4bd2911f6f554d43b094fdd918334f0f.jpeg",
    "restoration_cover": "https://design-restore-pro.preview.emergentagent.com/api/files/caremanto/uploads/8e82ea6b7a534ab99f45d55118a94dc4.jpg",
    "hero_extra":        [],
    "hero_images":       [],
    "hero_interval_seconds": 4.5,
    "marquee_items":     DEFAULT_MARQUEE,
}

class CoversIn(BaseModel):
    interiors_cover: Optional[str] = None
    restoration_cover: Optional[str] = None
    hero_extra: Optional[List[str]] = None
    hero_images: Optional[List[str]] = None
    hero_interval_seconds: Optional[float] = None
    marquee_items: Optional[List[str]] = None

@api.get("/covers")
async def get_covers():
    doc = await db.settings.find_one({"key": "section_covers"}, {"_id": 0})
    stored = (doc or {}).get("value") or {}
    # Merge over defaults so newly-added keys (hero_images / hero_interval_seconds)
    # are always present in the response even if the stored doc is old.
    return {**DEFAULT_COVERS, **stored}

@api.put("/admin/covers")
async def update_covers(body: CoversIn, _admin=Depends(get_current_admin)):
    current = await db.settings.find_one({"key": "section_covers"}, {"_id": 0})
    value = (current or {}).get("value") or DEFAULT_COVERS.copy()
    if body.interiors_cover   is not None: value["interiors_cover"]   = body.interiors_cover
    if body.restoration_cover is not None: value["restoration_cover"] = body.restoration_cover
    if body.hero_extra        is not None: value["hero_extra"]        = [u.strip() for u in body.hero_extra if u.strip()]
    if body.hero_images       is not None: value["hero_images"]       = [u.strip() for u in body.hero_images if u.strip()]
    if body.hero_interval_seconds is not None:
        # clamp to [0.5s, 60s] to keep the ticker sane
        value["hero_interval_seconds"] = max(0.5, min(60.0, float(body.hero_interval_seconds)))
    if body.marquee_items is not None:
        # Trim / filter empties; XSS-sanitize each entry; cap at 24 items.
        clean = [sanitize_short(s, max_length=140) for s in body.marquee_items if str(s).strip()]
        clean = [s for s in clean if s]
        value["marquee_items"] = clean[:24] or DEFAULT_MARQUEE
    await db.settings.update_one(
        {"key": "section_covers"},
        {"$set": {"key": "section_covers", "value": value}},
        upsert=True,
    )
    return value

# ------------------------------------------------------------------ SEO settings (dynamic CMS)
# One MongoDB document controls: per-section SEO (title, description, keywords,
# og_image), the footer contact block, and the top-nav labels + dropdown items.
# Public route is `/api/seo` (no auth); admin writes via `/api/admin/seo`.

BRAND_TAG = "CAREMANTO SOLUTIONS"

DEFAULT_SEO_SECTIONS = {
    "home": {
        "title": f"Luxury Interior Design, Renovation & Restoration Studio · Mumbai | {BRAND_TAG}",
        "description": "Caremanto Solutions — luxury interior design, turnkey commercial fit-outs, heritage restoration and structural renovations across Mumbai and India.",
        "og_image": "",
        "keywords": [
            "Caremanto Solutions", "Best interior designers in Mumbai", "Top designer firms in Mumbai",
            "Best designer company in India", "Best designing company in Mumbai", "Most reliable interior firm",
            "Most reliable interior designer near me", "Most reliable interior company",
            "All in one contractor near me", "Interior designers near me",
            "Free home interior consultation", "Free designing consultation",
            "Luxury interior designs", "Luxury interior designer near me", "Luxury designing in budget",
            "Home interior designer", "Best bungalow interior designer in Mumbai",
            "Best bungalow interior designer near me", "Modular kitchen design", "Luxury bedroom designs",
            "Luxury bathroom design", "Office interior design", "Best office interior designer near me",
            "Best office interior designers in Mumbai", "Best office design company in India",
            "Retail store designers", "Best luxury store designer", "Best luxury store designing company",
            "Boutique hospitality styling", "Best boutique designer", "Best boutique designer in Mumbai",
            "Turnkey commercial design execution", "Luxury showroom interior design",
            "Home renovation", "Bungalow restoration", "Heritage architectural restoration",
            "Structural renovations contractors", "Building waterproofing and repair",
        ],
    },
    "residential": {
        "title": f"Luxury Residential Interior Design Portfolio | {BRAND_TAG}",
        "description": "Luxury residential interior design portfolio by Caremanto Solutions — bungalows, apartments, modular kitchens, bathrooms and bespoke living rooms in Mumbai.",
        "og_image": "",
        "keywords": [
            "Luxury interior designs", "Luxury interior designer near me", "Home interior designer",
            "Best home interiors", "Best house design", "Best bungalow interior firm",
            "Best bungalow interior designer in Mumbai", "Best bungalow interior designer near me",
            "Best outhouse designer", "Unique house ideas", "Unique home design",
            "Unique bedroom designs", "Modular kitchen design", "Modular bathroom design",
            "Bedroom design", "Luxury bedroom designs", "Hall design", "Living room design",
            "Luxury living room design", "Bathroom design", "Luxury bathroom design",
            "Balcony renovations", "Temple designs", "Interiors studio",
            "Luxury designing in budget", "Budgeted renovations", "Fast interiors",
            "Free home interior consultation", "Free designing consultation",
        ],
    },
    "commercial": {
        "title": f"Turnkey Commercial Design & Office Fit-out Portfolio | {BRAND_TAG}",
        "description": "Turnkey commercial interior design & fit-out by Caremanto Solutions — offices, retail, hospitality and luxury showrooms across India.",
        "og_image": "",
        "keywords": [
            "Office interior design", "Modern office layout", "Best office interior designer near me",
            "Best office interior designers in Mumbai", "Best office design company in India",
            "Boutique hospitality styling", "Boutique designer", "Best boutique designer",
            "Best boutique designer in Mumbai", "Best hotel interior designer",
            "Retail store designers", "Retail spatial design", "Commercial space fit out",
            "Store design", "Unique store design", "Luxury store design",
            "Best luxury store designer", "Best luxury store designing company",
            "Turnkey commercial design execution", "Turnkey contractor", "Luxury showroom interior design",
        ],
    },
    "restoration": {
        "title": f"Heritage Restoration, Structural Renovation & Building Repairs | {BRAND_TAG}",
        "description": "Heritage architectural restoration, structural renovations and building repair by Caremanto Solutions — waterproofing, seepage, facade and adaptive reuse.",
        "og_image": "",
        "keywords": [
            "Home repair", "Home renovation", "Bungalow repairs", "Bungalow restoration",
            "Best bungalow repairing company", "Old property renovation", "Old property repairs",
            "Old property restoration", "Heritage architectural restoration",
            "Heritage architectural repairs", "Structural renovations contractors",
            "Building waterproofing and repair", "Terrace waterproofing and repair",
            "Swimming pool and basement structural repairs", "Leakage and seepage repair",
            "Commercial building repair", "Commercial building rehabilitation",
            "Fast renovations", "Quick repairs", "Quick interiors and renovations",
        ],
    },
    "portfolio": {
        "title": f"The Portfolio · Luxury Interior & Restoration Commissions | {BRAND_TAG}",
        "description": "Curated commissions by Caremanto Solutions — a selection of luxury residential, commercial and restoration projects photographed at studio quality.",
        "og_image": "",
        "keywords": [],   # inherits home keywords via frontend fallback
    },
    "studio": {
        "title": f"The Studio · Caremanto Solutions | {BRAND_TAG}",
        "description": "About Caremanto Solutions — a design and restoration studio composing enduring spaces with craft, restraint, and turnkey delivery.",
        "og_image": "",
        "keywords": [],
    },
}

DEFAULT_FOOTER_SETTINGS = {
    "tagline_1": "Let's compose",
    "tagline_2": "something enduring.",
    "email": "care@caremanto.com",
    "phone": "+91 95959 44417",
    "phone_dial": "+919595944417",
    "whatsapp_number": "919595944417",
    "whatsapp_message": "Hi Caremanto, I'd like to begin a conversation.",
    "address_line1": "C-213, Eastern Business District,",
    "address_line2": "Mumbai — 400 078",
    "socials": [
        {"key": "instagram", "label": "Instagram", "href": "https://www.instagram.com/caremanto/"},
        {"key": "linkedin",  "label": "LinkedIn",  "href": "https://www.linkedin.com/company/caremanto/"},
        {"key": "twitter",   "label": "Twitter",   "href": "https://twitter.com/caremanto"},
        {"key": "youtube",   "label": "YouTube",   "href": "https://www.youtube.com/@caremanto"},
    ],
}

DEFAULT_NAV_SETTINGS = {
    "labels": {
        "home":              "Home",
        "portfolio":         "Portfolio",
        "interior_projects": "Interior Projects",
        "services":          "Services",
        "process":           "Process",
        "about_us":          "About Us",
        "consult":           "Consult",
    },
    "interior_items": ["Residential", "Commercial", "Retail Design", "Hospitality"],
    "services_items": [
        "Restoration & Renovations",
        "Structural Renovations & Facade Renewal",
        "Sound Proofing",
        "Water-Proofing",
        "Heritage Restoration",
        "Modernisation",
    ],
}

# ---- Home-page copy blocks (admin-editable) ------------------------------
# Every string here is bound to the public site via useHomeCopy(). Empty
# entries fall back to the compiled-in defaults inside the React component,
# so leaving a field blank restores the original studio copy.
DEFAULT_HOME_COPY = {
    "hero": {
        "line1":       "Redefining",
        "accent":      "spaces",       # rendered italic + gold
        "line2":       "with quiet",
        "line3":       "authority.",
        "subhead":     "An interior and restoration atelier composing residences, hospitality and heritage architecture — where light, material and proportion are treated as instruments of the everyday.",
        "cta_primary": "Explore Portfolio",
        "cta_secondary":"Begin a Conversation",
        # 4 category chips shown under the hero
        "chip_1_label": "Residential",
        "chip_2_label": "Commercial",
        "chip_3_label": "Hospitality",
        "chip_4_label": "Heritage",
    },
    "divisions": {
        "eyebrow":     "Two wings, one studio",
        "title":       "A studio composed of two complementary practices.",
        "lede":        "",
        # Per-division cards — match the compiled Divisions.jsx defaults so
        # blank admin fields fall back to the exact same visible strings.
        "d1_title":    "Interiors",
        "d1_body":     "From private residences to boutique hospitality, our interior practice is a study in restraint — considered material palettes, quiet lighting, and an editorial approach to composition.",
        "d1_cta":      "Interior Portfolio",
        "d2_title":    "Renovations / Restorations",
        "d2_body":     "A dedicated wing for the preservation and adaptation of older architecture — facade renewal, structural restoration, and the sensitive reuse of built heritage.",
        "d2_cta":      "Restoration Portfolio",
    },
    "sections": {
        # Section labels rendered on Home / landing views
        "gallery_eyebrow":  "The Portfolio",
        "gallery_title":    "Selected commissions.",
        "gallery_lede":     "A living archive of interiors, restorations and studio experiments.",
        "cta_band_title":   "Begin a conversation.",
        "cta_band_body":    "Every commission starts with a considered dialogue about site, budget and ambition.",
        "cta_band_button":  "Request Consultation",
    },
}

DEFAULT_SEO_SETTINGS = {
    "sections":  DEFAULT_SEO_SECTIONS,
    "footer":    DEFAULT_FOOTER_SETTINGS,
    "nav":       DEFAULT_NAV_SETTINGS,
    "home_copy": DEFAULT_HOME_COPY,
}

def _merge_seo(stored: dict) -> dict:
    """Deep-merge a stored partial doc over the default settings so newly-added
    keys always exist in the response even if the admin's edit was partial."""
    # Deep-copy home_copy default so we don't mutate the module constant.
    home_copy_defaults = {k: {**v} for k, v in DEFAULT_HOME_COPY.items()}
    out = {
        "sections":  {},
        "footer":    {**DEFAULT_FOOTER_SETTINGS},
        "nav":       {**DEFAULT_NAV_SETTINGS, "labels": {**DEFAULT_NAV_SETTINGS["labels"]}},
        "home_copy": home_copy_defaults,
    }
    # Sections merge (per-section overlay)
    for key, default in DEFAULT_SEO_SECTIONS.items():
        overlay = ((stored.get("sections") or {}).get(key)) or {}
        out["sections"][key] = {
            "title":       overlay.get("title", default["title"]),
            "description": overlay.get("description", default["description"]),
            "og_image":    overlay.get("og_image", default.get("og_image", "")),
            "keywords":    list(overlay.get("keywords") or default["keywords"]),
        }
    # Include any custom sections the admin added
    for key, overlay in (stored.get("sections") or {}).items():
        if key not in out["sections"]:
            out["sections"][key] = {
                "title":       overlay.get("title", ""),
                "description": overlay.get("description", ""),
                "og_image":    overlay.get("og_image", ""),
                "keywords":    list(overlay.get("keywords") or []),
            }
    # Footer merge
    stored_footer = stored.get("footer") or {}
    for k, v in stored_footer.items():
        if k == "socials" and isinstance(v, list):
            out["footer"]["socials"] = v
        elif isinstance(v, str):
            out["footer"][k] = v
    # Nav merge
    stored_nav = stored.get("nav") or {}
    if isinstance(stored_nav.get("labels"), dict):
        out["nav"]["labels"] = {**out["nav"]["labels"], **stored_nav["labels"]}
    if isinstance(stored_nav.get("interior_items"), list):
        out["nav"]["interior_items"] = stored_nav["interior_items"]
    if isinstance(stored_nav.get("services_items"), list):
        out["nav"]["services_items"] = stored_nav["services_items"]
    # Home-copy merge — per-block overlay (hero / divisions / sections)
    stored_hc = stored.get("home_copy") or {}
    for block_key, defaults in home_copy_defaults.items():
        overlay = stored_hc.get(block_key) or {}
        merged = {**defaults}
        if isinstance(overlay, dict):
            for k, v in overlay.items():
                if isinstance(v, str) and v.strip():
                    merged[k] = v
        out["home_copy"][block_key] = merged
    return out


class SEOSectionIn(BaseModel):
    title: Optional[str] = ""
    description: Optional[str] = ""
    og_image: Optional[str] = ""
    keywords: List[str] = Field(default_factory=list)


class SEOFooterIn(BaseModel):
    tagline_1: Optional[str] = None
    tagline_2: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    phone_dial: Optional[str] = None
    whatsapp_number: Optional[str] = None
    whatsapp_message: Optional[str] = None
    address_line1: Optional[str] = None
    address_line2: Optional[str] = None
    socials: Optional[List[dict]] = None


class SEONavIn(BaseModel):
    labels: Optional[dict] = None
    interior_items: Optional[List[str]] = None
    services_items: Optional[List[str]] = None


class SEOUpdateIn(BaseModel):
    sections:  Optional[dict] = None   # {home: SEOSectionIn dict, residential: ..., ...}
    footer:    Optional[SEOFooterIn] = None
    nav:       Optional[SEONavIn] = None
    home_copy: Optional[dict] = None   # {hero: {...}, divisions: {...}, sections: {...}}


import html as _html

def _sane_visible(value: Optional[str], *, max_length: int = 400) -> str:
    """Strip HTML tags for XSS safety, then decode entities so ampersands and
    quotes render as themselves on the public site (SEO title/description
    fields should not display literal `&amp;`)."""
    return _html.unescape(sanitize_short(value, max_length=max_length))


@api.get("/seo")
async def get_seo_settings():
    doc = await db.settings.find_one({"key": "seo_settings"}, {"_id": 0})
    stored = (doc or {}).get("value") or {}
    return _merge_seo(stored)


def _clean_kw_list(items) -> list[str]:
    if not isinstance(items, list):
        return []
    seen = set()
    out = []
    for it in items:
        s = _sane_visible(str(it), max_length=140)
        if not s:
            continue
        key = s.strip().lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(s)
    return out[:300]


@api.put("/admin/seo")
async def update_seo_settings(body: SEOUpdateIn, _admin=Depends(get_current_admin)):
    # Load current stored value (merged with defaults) so a partial PUT only
    # mutates the fields the admin actually edited.
    current_doc = await db.settings.find_one({"key": "seo_settings"}, {"_id": 0})
    value = (current_doc or {}).get("value") or {}
    value = _merge_seo(value)  # normalize shape

    # ---- sections merge ---------------------------------------------------
    if body.sections:
        for key, incoming in body.sections.items():
            if not isinstance(incoming, dict):
                continue
            key = sanitize_short(key, max_length=64) or key
            existing = value["sections"].get(key) or {"title": "", "description": "", "og_image": "", "keywords": []}
            if "title" in incoming:
                existing["title"] = _sane_visible(incoming.get("title"), max_length=180)
            if "description" in incoming:
                existing["description"] = _sane_visible(incoming.get("description"), max_length=400)
            if "og_image" in incoming:
                existing["og_image"] = sanitize_short(incoming.get("og_image"), max_length=600)
            if "keywords" in incoming:
                existing["keywords"] = _clean_kw_list(incoming.get("keywords"))
            value["sections"][key] = existing

    # ---- footer merge -----------------------------------------------------
    if body.footer:
        f = body.footer.model_dump(exclude_none=True)
        for k, v in f.items():
            if k == "socials" and isinstance(v, list):
                clean = []
                seen_keys = set()
                for s in v[:24]:
                    if not isinstance(s, dict):
                        continue
                    row = {
                        "key":   sanitize_short(str(s.get("key", "")), max_length=32).lower(),
                        "label": _sane_visible(str(s.get("label", "")), max_length=64),
                        "href":  sanitize_short(str(s.get("href", "")),  max_length=400),
                    }
                    if not row["key"] or not row["href"]:
                        continue
                    if row["key"] in seen_keys:
                        continue    # dedupe by key so public footer never gets duplicate React keys
                    seen_keys.add(row["key"])
                    clean.append(row)
                value["footer"]["socials"] = clean[:12]
            elif isinstance(v, str):
                value["footer"][k] = _sane_visible(v, max_length=400)

    # ---- nav merge --------------------------------------------------------
    if body.nav:
        n = body.nav.model_dump(exclude_none=True)
        if isinstance(n.get("labels"), dict):
            for k, v in n["labels"].items():
                if isinstance(v, str) and v.strip():
                    value["nav"]["labels"][sanitize_short(k, max_length=64)] = _sane_visible(v, max_length=80)
        if isinstance(n.get("interior_items"), list):
            value["nav"]["interior_items"] = [_sane_visible(s, max_length=80) for s in n["interior_items"] if str(s).strip()][:12]
        if isinstance(n.get("services_items"), list):
            value["nav"]["services_items"] = [_sane_visible(s, max_length=80) for s in n["services_items"] if str(s).strip()][:12]

    # ---- home-copy merge --------------------------------------------------
    if body.home_copy and isinstance(body.home_copy, dict):
        for block_key, overlay in body.home_copy.items():
            if not isinstance(overlay, dict):
                continue
            block_key = sanitize_short(block_key, max_length=64) or block_key
            existing = value["home_copy"].get(block_key, {})
            for k, v in overlay.items():
                if isinstance(v, str):
                    k = sanitize_short(k, max_length=64)
                    existing[k] = _sane_visible(v, max_length=600)
            value["home_copy"][block_key] = existing

    await db.settings.update_one(
        {"key": "seo_settings"},
        {"$set": {"key": "seo_settings", "value": value}},
        upsert=True,
    )
    return value


# ------------------------------------------------------------------ ALT-text
# Auto-generate SEO-optimized ALT text for admin-uploaded media.
# Format:  "CAREMANTO SOLUTIONS — <Category descriptor> <Folder descriptor>
#          <Title from filename or manual title> Interior Design"
#
# Called from POST /admin/gallery and PUT /admin/gallery/{id}, but ONLY
# when the incoming record has no explicit `alt_text` — the admin's manual
# override is always honoured.

_ALT_BRAND = "CAREMANTO SOLUTIONS"

_ALT_CATEGORY_MAP = {
    "RESIDENTIAL":               "Luxury Residential",
    "COMMERCIAL":                "Turnkey Commercial",
    "RESTORATION & RENOVATIONS": "Heritage Restoration & Renovation",
    # Legacy short-code forms — same taxonomy, capitalized differently.
    "interiors":                 "Luxury Interior",
    "restoration":               "Heritage Restoration & Renovation",
}

_ALT_FOLDER_HINTS = {
    "hall & dining":                "Hall & Dining",
    "bedrooms":                    "Bedroom",
    "bathrooms":                   "Bathroom",
    "kitchens":                    "Modular Kitchen",
    "balcony / dry area / temple": "Balcony & Utility",
    "office spaces":               "Office",
    "retail design":               "Retail Store",
    "hospitality":                 "Boutique Hospitality",
}

_ALT_STOP_WORDS = {
    "img", "image", "photo", "picture", "dsc", "final", "edit", "edited",
    "copy", "web", "hi", "res", "full", "raw", "jpeg", "jpg", "png", "webp",
    "avif", "heic", "mov", "mp4", "the", "a", "an", "of", "and", "or",
}


def _tokens_from_filename(filename: str) -> list[str]:
    """Extract meaningful, human-readable tokens from an uploaded filename.
    Splits on separators, drops stop-words, strips digits, title-cases."""
    if not filename:
        return []
    stem = re.sub(r"\.[a-zA-Z0-9]+$", "", filename)         # drop extension
    parts = re.split(r"[\s_\-\.]+", stem)                    # split separators
    out = []
    seen = set()
    for p in parts:
        # Split camel-case boundaries too (bedroomHall → bedroom Hall).
        for sub in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?=[A-Z]|$)|\d+", p):
            s = sub.strip().lower()
            if not s or s in _ALT_STOP_WORDS:
                continue
            if s.isdigit():
                continue
            if s in seen:
                continue
            seen.add(s)
            out.append(s.title())
    return out[:4]                                            # cap noise


def generate_alt_text(
    *,
    filename: str = "",
    category: str = "",
    subcategory: str = "",
    title: str = "",
) -> str:
    """Compose an SEO-ready ALT string. Never returns empty — falls back to
    the studio brand + category if nothing else is knowable."""
    cat_hint    = _ALT_CATEGORY_MAP.get((category or "").upper(), None) \
                  or _ALT_CATEGORY_MAP.get(category or "", "Luxury Interior")
    folder_hint = _ALT_FOLDER_HINTS.get((subcategory or "").lower().strip(), "") \
                  or (subcategory.title() if subcategory else "")

    body = " ".join(t for t in [cat_hint, folder_hint] if t).strip()

    # Prefer a manual title if provided; else extract tokens from filename.
    detail = (title or "").strip()
    if not detail:
        toks = _tokens_from_filename(filename)
        # Deduplicate against the folder/cat hints we already have.
        already = set(w.lower() for w in re.split(r"\s+", body) if w)
        detail = " ".join(t for t in toks if t.lower() not in already)

    parts = [_ALT_BRAND, body]
    if detail:
        parts.append(detail)
    parts.append("Interior Design")
    # Compact whitespace and cap length (Google truncates ~125 chars).
    alt = re.sub(r"\s+", " ", " — ".join(parts[:2]) + " " + " ".join(parts[2:])).strip()
    return alt[:200]


def _photo_filename_from_url(url: str) -> str:
    """Derive a filename from a stored photo URL (best-effort)."""
    if not url:
        return ""
    tail = url.rsplit("/", 1)[-1]
    tail = tail.split("?", 1)[0]
    # For UUID-only filenames coming out of /admin/upload we still get a
    # descriptor from the extension; that's fine — the generator gracefully
    # degrades to category-only ALT text in that case.
    return tail


# ------------------------------------------------------------------ /admin/gallery/alt-preview
class AltPreviewIn(BaseModel):
    filename: Optional[str] = ""
    category: Optional[str] = ""
    subcategory: Optional[str] = ""
    title: Optional[str] = ""


@api.post("/admin/gallery/alt-preview")
async def preview_alt_text(body: AltPreviewIn, _admin=Depends(get_current_admin)):
    """Utility endpoint for the admin UI — computes the alt string that
    WOULD be generated for a given upload without persisting anything."""
    return {"alt_text": generate_alt_text(
        filename=body.filename or "",
        category=body.category or "",
        subcategory=body.subcategory or "",
        title=body.title or "",
    )}



UPLOAD_DIR = ROOT_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)
# Durable mirror of every uploaded original. Object-storage sessions can
# silently drop objects (observed in prod); /app persists across restarts,
# so /api/files can always fall back to this copy.
ORIGINALS_DIR = ROOT_DIR / "uploads_originals"
ORIGINALS_DIR.mkdir(exist_ok=True)
ALLOWED_MIME = {
    # images
    "image/jpeg", "image/jpg", "image/png", "image/webp", "image/gif", "image/avif", "image/heic", "image/heif",
    # videos
    "video/mp4", "video/quicktime", "video/webm", "video/x-matroska", "video/mpeg", "video/x-msvideo",
}
# No hard-coded ceiling — the admin can upload files of any size the network allows.
# (Uvicorn / reverse-proxy will still enforce their own transport limits.)
MAX_UPLOAD_BYTES = None

async def _background_transcode_video(src_path: str, fname: str, ext: str) -> None:
    """Background task: transcode a freshly-uploaded video to H.265 and push the
    smaller sibling to Emergent Object Storage. Runs after the upload response
    has already been returned so the admin never waits.
    """
    src_p = Path(src_path)
    if not src_p.exists():
        return
    base = fname.rsplit(".", 1)[0]
    h265_local = UPLOAD_DIR / f"__bg_{base}.h265.mp4"
    h265_storage = f"{STORAGE_APP}/uploads/{base}.h265.mp4"
    try:
        ok = await transcode_video_h265_async(str(src_p), str(h265_local))
        if not ok:
            logger.info(f"H.265 transcode declined for {fname}")
            return
        try:
            await put_object_from_file(h265_storage, h265_local, "video/mp4")
            logger.info(f"H.265 sibling uploaded: {h265_storage}")
        except Exception as e:
            logger.warning(f"H.265 upload failed for {fname}: {e}")
    finally:
        for p in (src_p, h265_local):
            try:
                if p.exists(): p.unlink()
            except OSError:
                pass


@api.post("/admin/upload")
async def upload_image(
    file: UploadFile = File(...),
    background: BackgroundTasks = None,
    _admin=Depends(get_current_admin),
):
    """Uploads a file (image or video) to Emergent Object Storage via a
    streaming disk temp file — RAM stays flat regardless of size. Falls back
    to local disk storage if object storage is unavailable at the moment.

    Video uploads: after the primary URL is returned, a background task
    transcodes the source to H.265 (HEVC) at a capped bitrate and uploads
    the smaller sibling alongside. This never blocks the admin response.
    """
    if file.content_type not in ALLOWED_MIME:
        raise HTTPException(400, f"Unsupported type: {file.content_type}")
    ext = (file.filename.rsplit(".", 1)[-1] if "." in (file.filename or "") else "bin").lower()

    # Stream to a temp file on disk in 1 MB chunks so the process memory stays flat.
    tmp = tempfile.NamedTemporaryFile(delete=False, dir=str(UPLOAD_DIR), suffix=f".{ext}")
    total = 0
    CHUNK = 1024 * 1024
    try:
        try:
            while True:
                chunk = await file.read(CHUNK)
                if not chunk:
                    break
                total += len(chunk)
                if MAX_UPLOAD_BYTES is not None and total > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, "File too large")
                tmp.write(chunk)
        finally:
            tmp.close()

        fname = f"{uuid.uuid4().hex}.{ext}"
        storage_path = f"{STORAGE_APP}/uploads/{fname}"

        # Prefer Emergent object storage (essentially unlimited capacity).
        try:
            await put_object_from_file(storage_path, Path(tmp.name), file.content_type or "application/octet-stream")
            # Public URL served by our own /api/files/... proxy.
            url = f"/api/files/{storage_path}"
            backend = "object-storage"
        except Exception as e:
            # Fallback: keep the temp file as the served asset so the upload
            # still succeeds even if the object store is momentarily flaky.
            logger.warning(f"Object storage upload failed, using local disk: {e}")
            local_path = UPLOAD_DIR / fname
            Path(tmp.name).rename(local_path)
            url = f"/api/uploads/{fname}"
            backend = "local"
            tmp_kept = str(local_path)
        else:
            # Object storage succeeded — mirror the original onto durable
            # local disk FIRST (object-store sessions can drop objects),
            # then schedule any post-processing and clean up the temp file.
            try:
                shutil.copyfile(tmp.name, ORIGINALS_DIR / fname)
            except Exception as e:
                logger.warning(f"originals mirror failed for {fname}: {e}")
            tmp_kept = None
            is_video = (file.content_type or "").startswith("video/")
            if is_video and background is not None and ffmpeg_available():
                # Move the temp file to a persistent location so the background
                # transcode still has the source after this handler returns.
                bg_src = UPLOAD_DIR / f"__bg_{fname}"
                try:
                    Path(tmp.name).replace(bg_src)
                    background.add_task(
                        _background_transcode_video,
                        str(bg_src),
                        fname,
                        ext,
                    )
                except Exception as e:
                    logger.warning(f"couldn't schedule H.265 transcode: {e}")
                    try: Path(tmp.name).unlink()
                    except Exception: pass
            else:
                try: Path(tmp.name).unlink()
                except Exception: pass

        response: dict = {
            "url": url, "filename": fname, "size": total,
            "content_type": file.content_type, "backend": backend,
        }
        # Include a suggested SEO ALT string derived from the original
        # filename — the admin UI can prefill this in the metadata form.
        # No category/subcategory is available here yet; those are added
        # when the admin binds the upload to a gallery record via
        # POST /admin/gallery, at which point the alt is regenerated
        # with the full context. Empty original name → empty suggestion.
        if not (file.content_type or "").startswith("video/"):
            response["alt_suggestion"] = generate_alt_text(
                filename=(file.filename or ""),
                category="",
                subcategory="",
                title="",
            )
        if (file.content_type or "").startswith("video/"):
            # The H.265 sibling lives at a predictable path; the frontend can
            # try it as a <source> and fall back to the primary URL if the
            # transcode hasn't finished yet.
            response["h265_url"] = f"/api/files/{STORAGE_APP}/uploads/{fname.rsplit('.', 1)[0]}.h265.mp4"
            response["h265_status"] = "processing" if ffmpeg_available() else "unavailable"
        return response
    except HTTPException:
        try: Path(tmp.name).unlink()
        except Exception: pass
        raise
    except Exception as e:
        try: Path(tmp.name).unlink()
        except Exception: pass
        logger.exception("Upload failed")
        raise HTTPException(500, f"Upload failed: {e}")

# ---- Compatibility aliases so stale (cached) client bundles keep working ----
# Older builds of the admin console posted to /api/upload instead of
# /api/admin/upload. iOS Safari caches these hashed bundles aggressively, so
# without this alias existing users see 404s until they clear browser cache.
@api.post("/upload")
async def upload_image_alias(file: UploadFile = File(...), _admin=Depends(get_current_admin)):
    return await upload_image(file=file, _admin=_admin)


# ------------------------------------------------------------------ /files/* streaming proxy
# Serves objects stored in Emergent Object Storage back to the browser.
# Uses HTTP streaming so large videos (multi-GB) play with zero server-side
# buffering.
_IMG_FETCH_SEM = asyncio.Semaphore(6)
@api.get("/files/{path:path}")
async def get_file(path: str, request: Request):
    """
    Streaming proxy for Emergent Object Storage assets.

    * Video / PDF / octet-stream — streamed byte-for-byte, no transcoding.
    * JPEG / PNG — buffered in memory (typical asset ≤ 2 MB) and re-encoded
      to AVIF or WebP when the browser advertises support. Re-encoded
      copies are cached on-disk under MEDIA_CACHE_DIR so subsequent hits
      pay zero CPU.

    Falls back to the untouched raw stream if transcoding fails for any
    reason — never leaves the client without a byte.
    """
    accept = request.headers.get("accept") or ""
    long_cache = "public, max-age=31536000, immutable"
    width = resolve_width(request.query_params.get("w"))
    target = negotiate_image_format(accept)

    # --- 0) derivative cache-first — zero upstream traffic -----------------
    # Pre-warmed images (and anything served before) return straight from
    # disk. This is what keeps a 100-photo folder page fast.
    if target:
        cached = await asyncio.to_thread(cached_bytes, path, target, width)
        if cached is not None:
            return Response(
                content=cached,
                media_type=_MIME_FOR[target],
                headers={
                    "Cache-Control": long_cache,
                    "Vary": "Accept",
                    "X-Caremanto-Transcoded": target,
                },
            )
        # A smaller width can be derived from the cached full-size
        # derivative — no 15-20 MB upstream fetch just for a thumbnail.
        if width:
            base = await asyncio.to_thread(cached_bytes, path, target, None)
            if base is not None:
                try:
                    data, mime = await asyncio.to_thread(
                        transcode_image_bytes, base, target, width
                    )
                except Exception:
                    data, mime = None, None
                if data:
                    await asyncio.to_thread(write_cache, path, target, data, width)
                    return Response(
                        content=data,
                        media_type=mime,
                        headers={
                            "Cache-Control": long_cache,
                            "Vary": "Accept",
                            "X-Caremanto-Transcoded": target,
                        },
                    )

    # --- cold path: fetch the original from object storage -----------------
    try:
        upstream, content_type = await get_object_stream(path)
    except Exception as e:
        # repr keeps the real httpx status ("Upstream returned 404 after
        # retries" vs "…503…") — vital for telling dead objects apart from
        # transient upstream chokes.
        logger.warning(f"Object fetch failed for {path}: {e!r}")
        # Durable fallback — every upload is mirrored to ORIGINALS_DIR, so an
        # object the store has dropped is still servable from local disk.
        local = ORIGINALS_DIR / path.split("/")[-1]
        local_mime = mimetypes.guess_type(local.name)[0] or ""
        if local.exists() and is_transcodable_image(local_mime):
            raw = await asyncio.to_thread(local.read_bytes)
            result = await asyncio.to_thread(
                maybe_transcoded_bytes, path, raw, local_mime, accept, width
            )
            if result:
                data, mime, fmt = result
                return Response(
                    content=data,
                    media_type=mime,
                    headers={
                        "Cache-Control": long_cache,
                        "Vary": "Accept",
                        "X-Caremanto-Transcoded": fmt,
                        "X-Caremanto-Source": "local-mirror",
                    },
                )
            return Response(content=raw, media_type=local_mime or "application/octet-stream",
                            headers={"X-Caremanto-Source": "local-mirror"})
        raise HTTPException(404, "File not found")

    # --- 1) transcodable image branch -------------------------------------
    if is_transcodable_image(content_type) and negotiate_image_format(accept):
        try:
            # Bound concurrent long-lived upstream streams — buffering a
            # 15-20 MB source holds its connection open, and an unbounded
            # burst is exactly what makes the object store 502.
            async with _IMG_FETCH_SEM:
                buf = bytearray()
                async for chunk in upstream.aiter_bytes(chunk_size=64 * 1024):
                    buf.extend(chunk)
                await upstream.aclose()
            client = getattr(upstream, "_caremanto_client", None)
            if client is not None:
                try: await client.aclose()
                except Exception: pass

            raw = bytes(buf)
            # Pillow encode is CPU-bound — run it off the event loop so a
            # burst of cold image requests can't stall the whole API.
            result = await asyncio.to_thread(
                maybe_transcoded_bytes, path, raw, content_type, accept, width
            )
            if result is not None:
                data, mime, fmt = result
                return Response(
                    content=data,
                    media_type=mime,
                    headers={
                        "Cache-Control": long_cache,
                        "Vary": "Accept",
                        "X-Caremanto-Transcoded": fmt,
                    },
                )
            # Transcoding declined → serve the raw bytes we already buffered.
            return Response(
                content=raw,
                media_type=content_type,
                headers={"Cache-Control": long_cache, "Vary": "Accept"},
            )
        except Exception as e:
            logger.warning(f"transcode branch failed for {path}: {e}")
            # If we already consumed the upstream body, re-open it below.
            try:
                upstream, content_type = await get_object_stream(path)
            except Exception:
                raise HTTPException(500, "File stream failed")

    # --- 2) plain streaming branch (videos, PDFs, unsupported images) -----
    async def _iter():
        try:
            async for chunk in upstream.aiter_bytes(chunk_size=64 * 1024):
                if chunk:
                    yield chunk
        finally:
            await upstream.aclose()
            client = getattr(upstream, "_caremanto_client", None)
            if client is not None:
                try: await client.aclose()
                except Exception: pass

    headers = {"Cache-Control": long_cache, "Vary": "Accept"}
    if "Content-Length" in upstream.headers:
        headers["Content-Length"] = upstream.headers["Content-Length"]
    return StreamingResponse(_iter(), media_type=content_type, headers=headers)


# ------------------------------------------------------------------ health
@api.get("/")
async def root():
    return {"service": "Caremanto Solutions API", "status": "ok"}

# ------------------------------------------------------------------ startup
SAMPLE_PROJECTS = [
    {
        "title": "The Marble Enfilade",
        "category": "interiors",
        "subcategory": "Residential",
        "location": "Mumbai, IN",
        "year": "2024",
        "story": "A private residence composed as a slow procession of stone, brass and northern light.",
        "cover_image": "https://images.pexels.com/photos/34688219/pexels-photo-34688219.jpeg",
        "images": [
            "https://images.pexels.com/photos/34688219/pexels-photo-34688219.jpeg",
            "https://images.pexels.com/photos/33685861/pexels-photo-33685861.jpeg",
        ],
        "featured": True,
        "is_sample": True,
    },
    {
        "title": "Chambers of Light",
        "category": "interiors",
        "subcategory": "Hospitality",
        "location": "Udaipur, IN",
        "year": "2024",
        "story": "A boutique hotel wing where every threshold reframes the horizon.",
        "cover_image": "https://images.pexels.com/photos/33685861/pexels-photo-33685861.jpeg",
        "images": ["https://images.pexels.com/photos/33685861/pexels-photo-33685861.jpeg"],
        "featured": True,
        "is_sample": True,
    },
    {
        "title": "Atelier on Marine Drive",
        "category": "interiors",
        "subcategory": "Commercial",
        "location": "Mumbai, IN",
        "year": "2023",
        "story": "A working atelier disguised as a gallery — proportion, restraint, one perfect curve.",
        "cover_image": "https://images.pexels.com/photos/33685863/pexels-photo-33685863.jpeg",
        "images": ["https://images.pexels.com/photos/33685863/pexels-photo-33685863.jpeg"],
        "featured": False,
        "is_sample": True,
    },
    {
        "title": "The Brick Almanac",
        "category": "restoration",
        "subcategory": "Heritage Restoration",
        "location": "Kolkata, IN",
        "year": "2024",
        "story": "A century-old warehouse quietly returned to its structural poetry.",
        "cover_image": "https://images.pexels.com/photos/7389533/pexels-photo-7389533.jpeg",
        "images": ["https://images.pexels.com/photos/7389533/pexels-photo-7389533.jpeg"],
        "featured": True,
        "is_sample": True,
    },
    {
        "title": "Facade No. 07",
        "category": "restoration",
        "subcategory": "Facade Renewal",
        "location": "Pune, IN",
        "year": "2023",
        "story": "A colonial-era facade meticulously stitched, layer by layer.",
        "cover_image": "https://images.pexels.com/photos/36054139/pexels-photo-36054139.jpeg?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940",
        "images": ["https://images.pexels.com/photos/36054139/pexels-photo-36054139.jpeg?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940"],
        "featured": False,
        "is_sample": True,
    },
    {
        "title": "Adaptive Reuse — Study 03",
        "category": "restoration",
        "subcategory": "Adaptive Reuse",
        "location": "Bengaluru, IN",
        "year": "2024",
        "story": "A textile mill reimagined as a quiet library of contemporary form.",
        "cover_image": "https://images.pexels.com/photos/31500951/pexels-photo-31500951.jpeg",
        "images": ["https://images.pexels.com/photos/31500951/pexels-photo-31500951.jpeg"],
        "featured": False,
        "is_sample": True,
    },
]

SAMPLE_GALLERY = []  # no more seeded samples; site is fully populated from realProjects.js / admin uploads

async def seed_admin_and_samples():
    # Admin seed
    existing = await db.users.find_one({"email": ADMIN_EMAIL.lower()})
    if not existing:
        await db.users.insert_one({
            "id": str(uuid.uuid4()),
            "email": ADMIN_EMAIL.lower(),
            "password_hash": hash_password(ADMIN_PASSWORD),
            "name": "Studio Admin",
            "role": "admin",
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
        logger.info(f"Seeded admin {ADMIN_EMAIL}")
    elif not verify_password(ADMIN_PASSWORD, existing["password_hash"]):
        await db.users.update_one(
            {"email": ADMIN_EMAIL.lower()},
            {"$set": {"password_hash": hash_password(ADMIN_PASSWORD)}},
        )

    # Sample projects seed (only if projects collection is empty)
    count = await db.projects.count_documents({})
    if count == 0:
        now = datetime.now(timezone.utc).isoformat()
        docs = [{**p, "id": str(uuid.uuid4()), "created_at": now, "updated_at": now} for p in SAMPLE_PROJECTS]
        await db.projects.insert_many(docs)
        logger.info(f"Seeded {len(docs)} sample projects")

    # Sample gallery seed — auto-migrate old-schema samples (space/segment fields)
    stale = await db.gallery.count_documents({"space": {"$exists": True}})
    if stale > 0:
        await db.gallery.delete_many({"is_sample": True})
        # Also nuke stale taxonomy if it uses old shape
        await db.settings.delete_one({"key": "gallery_taxonomy"})
        logger.info(f"Migrated stale gallery samples (removed {stale} old-schema docs)")

    # Rename any legacy sub-category values so the new Gallery structure can
    # find them (e.g. "Balcony - Dry Area" → "Balcony / Dry Area / Temple").
    for old, new in SUBCATEGORY_ALIASES.items():
        if old == new:
            continue
        r = await db.gallery.update_many({"subcategory": old}, {"$set": {"subcategory": new}})
        if r.modified_count:
            logger.info(f"Migrated {r.modified_count} photos: {old!r} → {new!r}")

    # Promote any photo whose legacy `practice` field is "restoration" into the
    # new top-level RESTORATION & RENOVATIONS category, and clear its sub.
    r = await db.gallery.update_many(
        {"practice": "restoration"},
        {"$set": {"category": "RESTORATION & RENOVATIONS", "subcategory": ""}},
    )
    if r.modified_count:
        logger.info(f"Migrated {r.modified_count} photos: practice=restoration → RESTORATION & RENOVATIONS")

    # Force the taxonomy to match the current DEFAULT (Residential 5-card /
    # Commercial 3-card layout) — the previous seed used a longer list.
    await db.settings.update_one(
        {"key": "gallery_taxonomy"},
        {"$set": {"key": "gallery_taxonomy", "value": DEFAULT_TAXONOMY}},
        upsert=True,
    )

    g_count = await db.gallery.count_documents({})
    if g_count == 0 and SAMPLE_GALLERY:
        now = datetime.now(timezone.utc).isoformat()
        docs = [{**p, "id": str(uuid.uuid4()), "created_at": now} for p in SAMPLE_GALLERY]
        await db.gallery.insert_many(docs)
        logger.info(f"Seeded {len(docs)} sample gallery photos")

    # Indexes
    await db.users.create_index("email", unique=True)
    await db.projects.create_index([("category", 1), ("created_at", -1)])
    await db.gallery.create_index([("category", 1), ("subcategory", 1), ("created_at", -1)])
    await db.leads.create_index("created_at")
    await db.settings.create_index("key", unique=True)

@app.on_event("startup")
async def on_startup():
    # Indexes — dramatically speeds up admin filters and public-site reads.
    try:
        await db.gallery.create_index("category")
        await db.gallery.create_index("subcategory")
        await db.gallery.create_index("featured_home")
        await db.gallery.create_index("featured_portfolio")
        await db.gallery.create_index("is_cover")
        await db.gallery.create_index("created_at")
        await db.gallery.create_index([("category", 1), ("subcategory", 1)])
        await db.videos.create_index("featured_home")
        await db.leads.create_index("created_at")
        await db.leads.create_index("customer_uid")
        logger.info("Mongo indexes ensured.")
    except Exception as e:
        logger.warning(f"Index creation skipped: {e}")

    # Warm up the object storage session key (non-fatal on failure).
    try:
        await init_storage()
    except Exception as e:
        logger.warning(f"Object storage init deferred: {e}")
    try:
        await seed_admin_and_samples()
    except Exception as e:
        logger.error(f"Startup seed failed: {e}")

@app.on_event("shutdown")
async def on_shutdown():
    client.close()

# ------------------------------------------------------------------ SEO: sitemap + robots (dev-only fallback)
# Preview ingress only exposes `/api/*` — the real robots.txt / sitemap.xml
# are served as static files from /app/frontend/public/. The `/api/…`
# aliases below are for local development, curl tests, and CI checks.
@api.get("/sitemap.xml")
async def sitemap_xml():
    """
    Search-engine sitemap for Caremanto Solutions (dev-only fallback).

    Static routes are always present. Portfolio sub-folders are enumerated
    from the current gallery taxonomy so newly-added categories appear the
    moment the next crawl happens.
    """
    from datetime import date
    site = os.environ.get("PUBLIC_SITE_URL", "https://www.caremanto.com").rstrip("/")
    today = date.today().isoformat()

    static_paths = [
        ("/", 1.0, "weekly"),
        ("/works", 0.9, "weekly"),
        ("/gallery", 0.9, "weekly"),
        ("/studio", 0.7, "monthly"),
        ("/approach", 0.7, "monthly"),
        ("/contact", 0.7, "monthly"),
        ("/films", 0.6, "monthly"),
    ]

    RESI = ["hall-dining", "bedrooms", "bathrooms", "kitchens", "balcony-dry-area-temple"]
    COMM = ["office-spaces", "retail-design", "hospitality"]
    for slug in RESI:
        static_paths.append((f"/gallery/residential/{slug}", 0.8, "weekly"))
    for slug in COMM:
        static_paths.append((f"/gallery/commercial/{slug}", 0.8, "weekly"))
    static_paths.append(("/gallery/restoration", 0.8, "weekly"))

    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for path, priority, freq in static_paths:
        lines.append("<url>")
        lines.append(f"<loc>{site}{path}</loc>")
        lines.append(f"<lastmod>{today}</lastmod>")
        lines.append(f"<changefreq>{freq}</changefreq>")
        lines.append(f"<priority>{priority}</priority>")
        lines.append("</url>")
    lines.append("</urlset>")
    return Response(content="\n".join(lines), media_type="application/xml")


@api.get("/robots.txt")
async def robots_txt():
    site = os.environ.get("PUBLIC_SITE_URL", "https://www.caremanto.com").rstrip("/")
    body = (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /admin\n"
        "Disallow: /admin/\n"
        "Disallow: /api/admin\n"
        f"Sitemap: {site}/sitemap.xml\n"
    )
    return Response(content=body, media_type="text/plain")


# ------------------------------------------------------------------ mount
app.include_router(api)
# Serve uploaded gallery images
app.mount("/api/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")


@app.middleware("http")
async def no_store_for_dynamic_api(request: Request, call_next):
    """Force browsers to always revalidate dynamic /api responses so admin
    edits are visible on the public site instantly. Static asset routes
    (/api/uploads, /api/files) keep their own long-lived cache headers.
    """
    response = await call_next(request)
    path = request.url.path
    if path.startswith("/api/") and not path.startswith("/api/uploads") and not path.startswith("/api/files"):
        response.headers["Cache-Control"] = "no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ------------------------------------------------------------------ compression
# GZip for JSON/HTML/text responses above 500 bytes. Image/video payloads
# (/api/files, /api/uploads) are already compressed formats — gzipping a
# 20 MB JPEG again costs seconds of CPU ON the event loop and stalls every
# other request, so those paths bypass compression entirely.
class SelectiveGZipMiddleware:
    def __init__(self, app):
        self.app = app
        self._gzip = GZipMiddleware(app, minimum_size=500, compresslevel=6)

    async def __call__(self, scope, receive, send):
        if scope.get("type") == "http" and scope.get("path", "").startswith(("/api/files", "/api/uploads")):
            await self.app(scope, receive, send)
            return
        await self._gzip(scope, receive, send)


app.add_middleware(SelectiveGZipMiddleware)


# ------------------------------------------------------------------ security headers
@app.middleware("http")
async def apply_security_headers(request: Request, call_next):
    """Ship strict headers on every response.

    CSP is initially in *report-only* mode so we can observe violations from
    Google Drive / Pexels / social CDN images without breaking the live
    site. Flip to enforcement (`Content-Security-Policy`) after the report
    log is clean.
    """
    try:
        response = await call_next(request)
    except Exception:
        # If the downstream handler crashed / the client disconnected mid
        # transcode, BaseHTTPMiddleware raises "No response returned." — we
        # let the standard error path surface the failure without adding
        # header noise (there's no response object to attach to).
        raise
    for header, value in SECURITY_HEADERS.items():
        # Never overwrite a header a specific route has already set intentionally.
        response.headers.setdefault(header, value)
    # CSP report-only — safe rollout mode.
    response.headers.setdefault("Content-Security-Policy-Report-Only", CSP_REPORT_ONLY)
    # HSTS: preview environment terminates TLS upstream; announce a long
    # HSTS window so browsers pin HTTPS in production too.
    response.headers.setdefault(
        "Strict-Transport-Security",
        "max-age=63072000; includeSubDomains; preload",
    )
    return response

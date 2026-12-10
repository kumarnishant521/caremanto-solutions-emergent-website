# Caremanto Solutions — PRD

## Original Problem Statement
> "So I have an interior designing business and simultaneously a wing for restoration and renovations. I need a UI/UX integrated website with seamless transitions between tabs. In the tabs and our works sections I need multiple dropdown boxes — one for interiors and other for restoration and renovation. High-profile, powerful, superior, classy feel. Reference: vividdesign.in — but ours should be superior."

Additional request: "There will be a lot of pictures — a separate dropdown for Gallery, filtered by **Space** (Bathroom / Bedroom / Kitchen…) and **Work Segment** (Furniture / TV Units / Wardrobe…). Must be customisable."

## User Choices
- Brand: **Caremanto Solutions** · Tagline: **Redefining Spaces**
- Contact form: **Store leads in DB + Resend email notifications**
- Portfolio content: **Sample projects seeded**; user will upload own images later
- Admin panel: **Yes** — extensible for future blogs, partnerships, features
- Design vibe: **Design agent choice** → Dark Luxury Editorial (Cormorant Garamond + Outfit, obsidian + gold)

## Architecture
- **Backend**: FastAPI (`/app/backend/server.py`) — cookie-based JWT auth, Motor (MongoDB), Resend via Emergent proxy, HTTPX async client.
- **Frontend**: React 19 + React Router 7 + framer-motion 11 + Lenis (smooth momentum scroll) + react-fast-marquee + Tailwind + shadcn/ui + Sonner toasts.
- **Design**: Dark editorial (`#0A0B0E` obsidian + `#C8A97E` gold), Cormorant Garamond serif + Outfit sans, grain overlay, framer-motion parallax hero, masked line-by-line reveal, editorial marquee, numbered manifesto chapters, staggered bento grids.

## API Endpoints (all under `/api`)
Public: `GET /`, `GET /projects[?category=…]`, `GET /projects/{id}`, `GET /gallery[?space=…&segment=…]`, `GET /gallery/taxonomy`, `POST /leads`
Auth: `POST /auth/login`, `GET /auth/me`, `POST /auth/logout`
Admin (cookie-auth): `POST/PUT/DELETE /admin/projects[/{id}]`, `POST/PUT/DELETE /admin/gallery[/{id}]`, `PUT /admin/gallery/taxonomy`, `GET /admin/leads`, `PATCH/DELETE /admin/leads/{id}`

## What's Implemented (2026-07-24 · v10 — Persistent pagination + Lightbox v2 + PhotoTile resilience)

### Persistent pagination state
- **Root cause fix**: `PhotoGrid` no longer resets `page` to 1 on every polling refresh. Now keys on a stable `photoIdKey` hash (`photos.map(p => p.id).join('|')`) so only a legitimate folder switch resets — array-reference churn from the 20s `useGallery` poll or window `focus` refetch is ignored.
- Added a clamp effect: if the photo count shrinks below the current page (upstream delete), page clamps to `max(1, totalPages)`.

### Per-card error placeholder
- New `<PhotoTile>` component wraps every gallery `<img>`. On `onError` it swaps to a muted Apple-neutral `bg-[#EAE8E3] animate-pulse` block with `aspect-ratio: 3 / 4` + `role='img'` + `aria-label='Image unavailable'`. Neighbours in the same masonry column stay visible and un-shrunken. Testid: `photo-tile-error`.

### Shared preloader hook
- Extracted `lib/useGalleryPreloader.js` — one named hook for both `/works` and `/gallery`. Warms Page N-1 and Page N+1 via `new Image()` (no resolution downgrade — asks 900px). Iter-28 refinement keys effect on `photoIdKey` so 20s polls don't re-run the preloader on identical content.

### Lightbox v2 — blackout & aspect fix
- Backdrop reset to spec: `bg-black/95` + `backdrop-blur-md` (was `bg-black/90` + `backdrop-blur-xl` in iter 27).
- Image sized `max-h-[85vh] w-auto max-w-full object-contain` inside a centered flex container — never crops, clips, or shows black missing frames on cold arrow-clicks.
- **Body scroll lock** via `useEffect` on `document.body.style.overflow = 'hidden'` while the modal is mounted; restored on close.
- **Directional slide animations** via `<AnimatePresence mode='popLayout' custom={direction}>` + `slideVariants` (enter: x:60/-60, center: x:0, exit: x:-60/60) with spring transition (stiffness 340, damping 34, mass 0.9). Next / Prev / Keyboard / Swipe all set the direction before advancing.
- Per-image `portfolio-card-skeleton` shimmer (iter 27) still guards against black flash during decode.

### Testing
- iter28 → Frontend **100%**. Persistent pagination verified via focus-refetch and natural 22s poll cycle. PhotoTile error placeholder verified via `imgs[0].dispatchEvent(new Event('error'))` — 14 neighbours intact + 1 placeholder. Lightbox scroll lock, directional slide transforms, and sizing all confirmed.

## What's Implemented (2026-07-24 · v9 — Luxury editorial polish + Lightbox re-engineering)

### Lightbox re-engineering
- Full-screen container: `bg-black/90` + `backdrop-blur-xl` + safe-area padding for modern mobile devices (`env(safe-area-inset-top/bottom)`).
- All 4 toolbar/arrow buttons are now **round pills** (`rounded-full` + `border-white/25` + `backdrop-blur-md`) with subtle `hover:bg-white/10`.
- Every button wrapped in `<motion.button>` with `whileTap={{ scale: 0.92 }}` for springy tactile feedback.
- New inner `<LightboxImage>` component tracks per-image load state and renders a `portfolio-card-skeleton` shimmer inside a `min-h-[50vh] md:min-h-[60vh]` container — no more "black flash" when advancing to an un-decoded image.
- Image kept at `object-contain` + `max-h-[80vh]` — never crops.
- Counter uses `font-mono-alt` + wide tracking for the "06 / 15" editorial feel.
- Exit animation snapped to 0.22s.

### Framer Motion micro-interactions
- Category tabs on `/works` and `/gallery` share a `layoutId` sliding underline (Framer Motion spring 380/32) — Vercel-style glide between Residential / Commercial / Restoration.
- `.portfolio-item-card` global CSS hover: `transform: scale(1.012)` over `cubic-bezier(0.16, 1, 0.3, 1)` for a subtle Apple lift. Respects `prefers-reduced-motion`.

### Mobile-first polish
- `ConsultationModal` overlay bumped to `backdrop-blur-xl` + safe-area padding.
- Mobile nav drawer adds `pb-[env(safe-area-inset-bottom)]`.
- Home icon + hamburger toggle grouped in one flex container so they always sit adjacent on the right edge.

### Naming polish
- Renamed `data-testid` on `/gallery` tabs from `category-tab-<slug>` to `gallery-category-tab-<slug>` for parity with `/works`.

### Testing
- iter27 → Frontend **100%**. All layoutId animation, round-pill styling, skeleton-in-lightbox, mobile safe-area, ConsultationModal blur-xl, portfolio-item-card hover scale — all verified.

## What's Implemented (2026-07-24 · v8 — Admin thumb sweep, Divisions CMS, Smart Grid Assistant)

### Admin thumbnail-compression + lightbox sweep
- **AdminPortfolio**: thumbnails now use `thumbUrl(image, 300)` + `loading='lazy'` + `decoding='async'`. Preview cards are `<button data-testid='portfolio-preview-<id>'>` that open the shared `<Lightbox testIdPrefix='admin-portfolio'>` — same prev/next/keyboard/swipe as public viewer.
- **AdminVideos**: poster `<img>` uses `thumbUrl(poster, 400)` + lazy/async attrs. `<video>` fallback adds `preload='metadata'` so cold-start no longer streams the full clip.
- **AdminCovers**: already on `SmartImage` (iter 24 blur-up skeleton) — untouched.

### Divisions band → Home Copy CMS
- Rewrote `components/Divisions.jsx` to bind every user-facing string via `useHomeCopy('divisions', …)`.
- New public testids: `divisions-eyebrow`, `divisions-headline`, `divisions-lede`, `division-title-0/1`, `division-body-0/1`, `division-cta-0/1`.
- Backend `DEFAULT_HOME_COPY.divisions` aligned with the studio's live copy so clearing an admin field falls back to exactly what the site renders today (single source of truth is now the backend).

### Smart Grid Assistant (NEW)
- New `AdminGridAssistant.jsx` mounted under `GRID LAYOUTS → Smart Grid` sub-toggle.
- 8 curated Bento presets, each rendered as a mini 3-column masonry preview using the studio's actual featured photos: `Asymmetric Hero Lead`, `Balanced Dual-Column`, `Editorial Showcase`, `Feature Mosaic`, `Portrait Rhythm`, `Landscape Focus`, `Gallery Wall`, `Featured First`.
- One-click **Apply Layout** → rewrites `home_order` via `PUT /api/admin/gallery/home-sequence` on the top 12 `featured_home` photos. Slots remain fully editable in `HERO & COVERS → Home Sequence` (no read-only lock).
- Preview thumbnails use `thumbUrl(src, 200)` so the preset grid never hammers the network with full-res images.

### Polish
- `Lightbox` exit animation set to 0.22s snappy transition — no more 2s DOM ghost on close.

### Testing (iteration 26)
- Backend 100%, Frontend 95% → surfaced a spec-vs-impl mismatch on Divisions blank-fallback (backend defaults vs frontend caller defaults) which was resolved by aligning backend `DEFAULT_HOME_COPY.divisions` to match the compiled studio copy. Backend is now the single source of truth for Home Copy defaults.

## What's Implemented (2026-07-24 · v7 — Admin nav restructure + Home Copy CMS + real-time sync + Apple skeletons)

### Admin console — streamlined 4-tab navigation
- **GALLERY** (Photos / Videos sub-toggle)
- **HERO & COVERS** (Home Sequence / Portfolio Features / Hero Covers sub-toggles)
- **GRID LAYOUTS** (Projects — Smart Grid Assistant visual preset redesign deferred to next round)
- **TEXT CUSTOMIZATION** (SEO Keywords · Home Page Copy · Footer · Nav)
- Leads accessible via a header pill + slide-over (kept out of primary nav per spec).

### Home Page Copy CMS
- New `Home Page Copy` sub-tab inside Text Customization edits every static string on the Home Page: hero headline (line1/accent/line2/line3), sub-headline, CTA labels, category chips, Divisions band eyebrow/title/lede + per-card copy/CTAs, section labels and CTA-band copy.
- Backend `DEFAULT_HOME_COPY` + `_merge_seo` overlay + PUT sanitizer: empty strings never overwrite defaults, so blanking a field restores the compiled string.
- Frontend `useHomeCopy(block, defaults)` hook wired into `Hero.jsx`; Divisions.jsx / marquee / section labels ready to bind in the follow-up round.

### Real-time synchronization
- `SiteSettingsProvider` and `useGallery` both poll every 20s + refetch on window `focus` — admin edits publish across every open tab within one poll cycle. No manual refresh required.
- Save clears the `caremanto:site-settings` localStorage so subsequent visits hydrate fresh.

### Apple-style skeleton loaders
- New `SkeletonGrid.jsx` — shimmer-blur placeholder tiles that preserve the 3-column masonry.
- Replaces "Loading portfolio…" / "Loading references…" text in `/works` and `/gallery` — no more unstyled flashes on cold start.

### Public Lightbox — ±3 neighbour preload
- Preloads 3 previous + 3 next images on every navigation event so arrow clicks are zero-lag.

### Admin gallery UX
- Photo grid renders 24-per-page pagination with **[Prev]/Next selectors at TOP AND BOTTOM** (`admin-pager-top`, `admin-pager-bottom`).
- Admin lightbox now reuses the shared `<Lightbox>` (testIdPrefix='admin') so admins get prev/next arrows + keyboard + swipe + neighbour preload.

### AdminSEOManager save fix (iteration 25 hotfix)
- Removed unreliable functional-updater "steal latest" trick — now uses `doc` state directly.
- Error toast payload always coerced to a string (was crashing ErrorBoundary when FastAPI returned a Pydantic error array).

### Testing
- iter24 → 100% backend (15/15), frontend 65% (surfaced the SEO save crash).
- iter25 hotfix → 100% frontend & backend across save flow, real-time sync, blank-fallback and regression.

## What's Implemented (2026-07-24 · v6 — Lightbox overhaul + pagination engine + auto ALT tags)

### Lightbox
- New shared `components/Lightbox.jsx` (used by both /works and /gallery via `testIdPrefix`).
- Floating prev/next chevrons with hairline borders; icon-only Share button in the top toolbar.
- Keyboard: ArrowLeft / ArrowRight / Escape. Pointer-drag swipe (>60px horizontal threshold).
- Neighbouring photos preloaded via `new Image()` so navigation feels instant.
- Removed all "Share as Pin ↗" pills and the `↗` overlays from gallery grid thumbnails. Share functionality preserved (Web Share API → clipboard fallback).

### Pagination + preload engine
- `Pagination.jsx` rewritten with numeric page selectors `[01] [02] [03] … [Next →]` (ellipsis for long ranges, active-page highlighted).
- WorksPage + GalleryPage preload Page N-1 and Page N+1 thumbnails via `prefetchImageUrls` when the page index changes.
- Page-change scroll target is now the grid element (`.scrollIntoView({block:'start'})`) — editorial header stays put.

### Cover-card blur-up skeleton
- `SmartImage` now renders `.smartimg-skeleton` (shimmer + blur) until the image fires `onLoad`, eliminating broken-card glitches on cold-start folder covers.

### Backend — automated ALT-tag generator
- New `generate_alt_text()` in `server.py` composes SEO-ready ALT strings from filename tokens + category descriptor + folder hint (e.g. `CAREMANTO SOLUTIONS — Luxury Residential Bathroom Interior Design`).
- Applied to `POST /admin/gallery` and `PUT /admin/gallery/{id}` — NEVER overwrites a manual `alt_text` override; regenerates only when both the incoming payload AND the existing record are empty.
- New `POST /api/admin/gallery/alt-preview` endpoint for the admin UI.
- `/admin/upload` now includes `alt_suggestion` in its JSON response.
- Frontend `altFor()` (`lib/seo.js`) reads `photo.alt_text` when present so all `<img>` renderings across grid / lightbox / cover cards inherit the stored alt.

### Testing
- iteration_22.json → 100% backend (9/9 pytest); GalleryPage lightbox migration bug caught + fixed in iteration_23.json → 100% frontend & backend.

## What's Implemented (2026-07-24 · v5 — Hero polish, strict service routing, editorial IA expansion)

### Hero
- Headline scaled ~25% down (`clamp(1.8rem,4.9vw,4.15rem)`) so it no longer overpowers the background asset.
- CTAs `Explore Portfolio` / `Begin a Conversation` compact (padding 10x20, 11px, 0.28em letter-spacing).
- Category strip reordered → 01 Residential · 02 Commercial · 03 Hospitality · 04 Heritage.

### Nav
- Explicit **Home icon button** (`data-testid=nav-home-icon` + mobile equivalent) on both desktop and mobile headers.
- Services dropdown now routes ONLY the exact "Restoration & Renovations" item to `/works?cat=RESTORATION%20%26%20RENOVATIONS`. Every other service (Heritage Restoration, Modernisation, Water-Proofing, Sound Proofing, Structural Renovations & Facade Renewal) opens the Consultation modal pre-filled with the clicked service label.

### Divisions / Hydration
- Removed `01/02 / DIVISION` badge overlays from the two Divisions cover cards.
- Home gallery cards now reserve an aspect-locked skeleton (`.portfolio-card-skeleton` shimmer, respects `prefers-reduced-motion`) until each image decodes — no FOUC on cold-start, column-count/watermark protection unchanged.
- Divisions cover images sit on a `bg-[var(--bg-2)]` canvas until they decode.

### Footer + Editorial IA
- Restructured footer to 4-2-2-2-2 grid: tagline, Studio+Practices, About Us, Insights, Contact+Follow.
- Interiors/Restoration links now use the correct `?cat=RESIDENTIAL` / `?cat=RESTORATION & RENOVATIONS` param.
- **Insights** section → `/insights/articles`, `/insights/blogs`, `/insights/news`, `/insights/guidance`.
- **FAQ** section → `/faq`.
- **About Us** expanded → `/about/team`, `/about/accreditation`, `/about/recognitions`, `/about/awards`, `/about/locations`.
- All 10 new pages powered by a single `EditorialPage.jsx` (per-preset title/lede/hint + sibling nav + `Begin a Conversation` CTA). Verified 100% via iteration_21.json.

## What's Implemented (2026-07-18 · v4 — Dynamic SEO/Footer/Nav CMS)

### Dynamic SEO Manager (NEW)
- **Backend**: `GET /api/seo` (public) + `PUT /api/admin/seo` (auth). Single `settings` doc with key `seo_settings` stores `sections` (home/residential/commercial/restoration/portfolio/studio × {title, description, og_image, keywords[]}), `footer` (tagline_1/2, email, phone, phone_dial, whatsapp_number, whatsapp_message, address_line1/2, socials[]), and `nav` (labels{home/portfolio/interior_projects/services/process/about_us/consult}, interior_items[], services_items[]). Deep-merge fallback so defaults always fill missing keys. XSS-hardened via bleach + html.unescape so `&` renders correctly. Keyword & social dedup are case-insensitive.
- **Frontend**: `SiteSettingsProvider` (`lib/useSiteSettings.jsx`) fetches once at boot, caches to `localStorage['caremanto:site-settings']` for zero-flicker rerenders. `useSEOFor({sectionKey, category, folder})` hook feeds `Head.jsx` on HomePage / WorksPage / GalleryPage / PortfolioPage. Nav.jsx + Footer.jsx consume dynamic labels / dropdown items / contact block / socials with static fallbacks.
- **Admin UI**: New `SEO · Content` tab in AdminDashboardPage. Three subtabs (SEO Keywords & Meta / Footer Content / Navigation Text). Per-section chip editor with add/remove/bulk-import. Instant publish (Save = live). Verified via 12/12 pytest + admin E2E (iteration_20.json).

## What's Implemented (2026-07-17 · v3 — resilience + unlimited storage)

### Public site
- **Home**: Ken Burns hero slideshow driven by backend `hero_images` + `hero_interval_seconds` config; editorial marquee (`INTERIORS ✦ RESTORATION ✦ REDEFINING SPACES ✦ SERVICES`) with fully symmetric spacing; Divisions section; masonry HomeGallery with natural aspect ratios (watermark-safe).
- **/works — Portfolio landing**: three category tabs (RESIDENTIAL / COMMERCIAL / RESTORATION & RENOVATIONS). Residential = exactly 5 unique folder cards, Commercial = 3 folder cards, Restoration = direct grid. Clicking a folder card routes to `/works?folder=<name>` child view with "← Back to Folders" navigation.
- **/gallery — Reference library**: mirrors the Portfolio structure; folder cards → folder modal → lightbox with "Share as Pin ↗" (Web Share API + clipboard fallback).
- **/films**: public video wall from `/api/videos`.
- **Footer**: contact = `care@caremanto.in`; four social icons (Instagram / LinkedIn / Twitter / YouTube) with placeholder handles.
- **Global error boundary + axios guard**: unhandled rejections from failed API calls no longer surface the CRA "Uncaught runtime errors" overlay; the site shows a graceful "Something needed a quiet reset" screen with a Reload button on any React exception.
- **Meta**: Open Graph + Twitter card + Pinterest rich-pin tags on every URL for magazine-style link previews.
- **Cache**: `no-store` headers on `index.html` so future bundle updates propagate to iOS Safari immediately.

### /admin console (6 tabs, passless auto-login)
- **Gallery** — Folder Manager section (clickable folder chips → slide-out drawer with Cover Picker + Bulk Reassign + Delete). Individual photo CRUD with cascading Parent/Sub-folder dropdowns.
- **Portfolio** — Portfolio Feature Manager (per-photo `featured_portfolio` toggle, category filter, featured-only filter, bulk feature/un-feature).
- **Hero · Covers** — Hero Slideshow Configuration (interval seconds + gallery-photo multi-select) + Division Cover Cards.
- **Videos** — CRUD + device video uploads.
- **Projects** — CRUD.
- **Leads** — status changes + reply-via-email + delete.

### Storage & resilience (2026-07-17)
- **Emergent Object Storage** for every admin upload — essentially unlimited capacity. Uploads stream from a temp file on disk (1 MB chunks, flat RAM footprint), get PUT to the object store, and are served back through `/api/files/{path:path}` as a streaming proxy with 1-year immutable cache headers. Fallback to local disk if the object store is momentarily unavailable.
- **Legacy `/api/uploads/…`** static route preserved for pre-existing files.
- **Compatibility alias** `POST /api/upload` → `/admin/upload` for any client still on a stale bundle.

### Iteration 17 (2026-07-18) — Admin drawer resilience (iteration 16 retest)
**MEDIUM regression from iteration 16 FIXED**: `AdminFolderManager.load()` used to wipe `photos` state on any transient empty `/gallery` response, which collapsed the open FolderDrawer body to 'No photographs' mid-interaction. Guard added: only replace `photos` when response is a non-empty array; otherwise keep the last-good snapshot.
- **Retest verified 100%** — Hall & Dining drawer stays populated at 156 tiles across 3 rapid Portfolio toggles. Pagination surfaces all still work. Portfolio page renders 21 curated photos.

### Iteration 16 (2026-07-18) — Editorial Pagination + Admin Toggle Fix
**A. Pagination**: Every sub-category folder now caps at 15 photos per page with a minimalist `Page NN of NN · ← Previous · Next →` switcher (`/app/frontend/src/components/Pagination.jsx`). Instant scroll-to-top on page change. Single-page folders (≤ 15 photos) render NO pagination. Solves the 'half photos missing' issue for large folders (Hall & Dining = 156, Bedrooms = 82) — browser no longer overwhelmed by 100+ lazy-loading images at once.
**B. Admin Portfolio toggle stale-closure bug** (iteration_15 HIGH bug) — fixed via optimistic-patch local state in FolderDrawer. Button caption flips instantly (<500 ms); rolls back on PUT failure.
- Testing: iteration_16 → 95% pass, iteration_17 retest → **100% pass** on all pagination + toggle scenarios.

### Iteration 15 (2026-07-18) — Dedicated /portfolio + Services Prefill
**User report**: Portfolio button + all Interior Projects / Services dropdown items landed on the same Residential page. Fixed by:
- Nav was writing `?category=…` but WorksPage reads `?cat=…` → mismatch caused silent fallback to Residential.
- Dropdown labels weren't mapped to the UPPERCASE constants inside WorksPage.
- Portfolio button now uses `useNavigate('/works')` + explicit scroll-to-top + clears any stale query params.
- New `INTERIOR_ROUTE` map resolves each dropdown label to the exact `{cat, folder}` tuple (Retail Design + Hospitality both resolve to Commercial category with the folder opened).
- New `isRestorationService` regex routes Services items containing "Restoration"/"Renovation" to the gallery, and every other Services item opens the Consultation modal via `useConsultation().open()` — no page navigation.
- Both desktop and mobile drawer updated.

**Testing**: iteration_14 100% pass (15/15 nav flows verified live via Playwright).

### Iteration 13 (2026-07-18) — Layout Restore v2 (Picture 2 masonry)
**User feedback**: Iteration 11's `object-cover` + fixed `aspect-ratio: 4/5` was cropping landscape shots into uniform squares and clipping the CAREMANTO watermark. User sent Picture 2 reference — true natural-aspect column masonry.

**Fix shipped**:
- New `.portfolio-gallery-container` + `.portfolio-item-card` CSS in `/app/frontend/src/index.css` — exact spec from the studio brief (column-count 3/2/1, break-inside: avoid, width 100%, height auto, `object-fit: contain !important`).
- **HomeGallery rewritten** with plain `<img width=100% height=auto>` tags — no SmartImage wrapper, no aspect-ratio lock. Natural aspect ratios preserved end-to-end. Verified 5 distinct card heights across 12 tiles at 1440 × 900 viewport.
- **WorksPage + GalleryPage folder-photo grid** updated to the same `.portfolio-gallery-container` layout — natural-aspect masonry inside every folder modal, no cropping.
- Every image uses `loading=eager` + `fetchPriority=high` for the first 3, `loading=lazy` for the rest — coupled with iteration 12's WebP/AVIF transcoder this delivers Picture 2 visual + Picture 1's performance goal.

**Testing**: verified live — 3 columns, 24 px gap, `object-fit: contain`, watermarks visible on every photograph.

### Iteration 12 (2026-07-18) — Phase 2 Media Pipeline
**On-the-fly WebP + AVIF image transcoding at `/api/files/{path}`**
- New `/app/backend/media_transcoder.py` — negotiates target format from HTTP Accept header (AVIF > WebP > raw), encodes via Pillow 12.3's native encoders, caches encoded copies on-disk at `/app/backend/.media_cache/{sha1}.{fmt}`.
- Verified: **14.7 MB source JPEG → 1.16 MB WebP (92% reduction)** / 1.36 MB AVIF (91% reduction). Second request served from cache in <200 ms.
- Safety guard: sources > 6 MB (configurable via `MAX_TRANSCODE_BYTES`) fall back to the raw stream to prevent cold-encode ingress 502s.
- Response headers: `Content-Type: image/{webp|avif}`, `Vary: Accept`, `Cache-Control: public, max-age=31536000, immutable`, `X-Caremanto-Transcoded: {fmt}`.
- Non-image content (videos, PDFs) passes through untouched.

**Video H.265 (HEVC) transcoding on admin upload**
- ffmpeg 5.1 installed on the container.
- `POST /api/admin/upload` now accepts a `BackgroundTasks` — when the uploaded file is `video/*`, a background subprocess transcodes to H.265 at 2500 kbps max, uploads the smaller sibling as `{stem}.h265.mp4` to Emergent Object Storage. Never blocks the admin response.
- Upload response includes `h265_url` and `h265_status` for video uploads so the frontend can use `<source src=h265>` with graceful fallback.

**Middleware hardening**
- `apply_security_headers` now correctly propagates downstream exceptions (client disconnect during transcode no longer surfaces as a `RuntimeError: No response returned.`).

**Deliverables**
- `/app/memory/SEO_COPY_PREVIEW.md` — side-by-side current-vs-proposed copy for user review (nothing published; awaits "publish" or edits).
- `/app/memory/CLOUDFLARE_RUNBOOK.md` — 9-step runbook to activate Cloudflare CDN when caremanto.in DNS is switched over.
- `/app/backend/tests/test_iteration12_transcode.py` — 11 pytest cases (100% pass, serial run).

**Testing**: iteration_11 + iteration_12 combined = **24/24 pytest pass (100%)**.

### Iteration 11 (2026-07-18) — Grid Restore + SEO / Security / Performance Foundation
**A. Grid restore (P0 hotfix):**
- Reverted the asymmetric bento (user disliked the letterbox padding) → back to the clean CSS multi-column masonry (`columns-1 sm:columns-2 lg:columns-3`) matching the original site look.
- `object-fit: cover` + `object-position: 50% 100%` — photos fill their cells with no random padding, and if any crop is needed it comes off the TOP so the studio watermark at the bottom stays visible.
- **Blank-tile race-condition fix** in `SmartImage`: cached images that completed loading before React attached `onLoad` used to stay at opacity 0 forever. Now `useEffect` checks `img.complete && naturalWidth > 0` on mount and syncs state.

**B. Performance (Rules A + B):**
- **GZipMiddleware** on FastAPI — verified `/api/gallery` compressed 147 KB → 20 KB (86 %).
- Long-lived `Cache-Control: public, max-age=31536000, immutable` on `/api/files/*` origin (Cloudflare edge policy in production may need a Cache Rule to preserve this).
- Hover prefetch (iteration 9) + SmartImage race fix (iteration 11) mean folder modals open effectively instantly on second visit.
- Layout-shift guard already in place: every `SmartImage` locks its container to a CSS `aspect-ratio`.

**C. SEO (Rule C):**
- **JSON-LD** structured data injected into `/public/index.html` as `@graph` — LocalBusiness + ProfessionalService + Organization + WebSite. Includes name, phone, email, address (Mumbai, 400078), areaServed (Mumbai + India), hasOfferCatalog with all 7 studio services.
- **Per-route SEO**: new `Head` component (dep-free) sets `<title>`, `<meta description>`, `<link rel=canonical>`, OG title/description/image, and page-specific `keywords`. Applied to Home, Works, Gallery, Studio, Contact, Approach — each with unique keyword-rich copy.
- **Keyword-rich alt tags** on every portfolio thumbnail (Home / Works / Gallery).
- **Static `robots.txt` and `sitemap.xml`** at `/public/` root — sitemap enumerates every deep folder (5 residential + 3 commercial + restoration).
- **Draft services copy** at `/app/memory/SEO_COPY_DRAFT.md` — awaits your review before we swap it into Divisions.jsx.

**D. Security (Rule D):**
- **Security headers middleware** on every response: X-Frame-Options DENY, X-Content-Type-Options nosniff, Referrer-Policy strict-origin-when-cross-origin, Permissions-Policy (camera/mic/geo/payment all denied), Strict-Transport-Security (2-year HSTS with preload).
- **CSP in report-only mode** — strict policy shipped as observation-only so we can catch violations from Google Drive / Pexels / Emergent Object Storage before enforcement.
- **XSS sanitization** via `bleach.clean(strip=True)` on every free-text lead / marquee / nav field. Verified with `<script>alert(1)</script>Bob` → stored as `alert(1)Bob` and `<img onerror=alert(2)>Hi` → stored as `Hi`.
- **SQL injection**: not applicable — Motor (async MongoDB) uses BSON-parameterized ops everywhere; no raw query string concatenation.
- **HTTPS/TLS**: enforced by Emergent platform ingress + long HSTS header.
- **Regression pytest** at `/app/backend/tests/test_iteration11_security.py` — permanent guard on all 13 security + performance assertions.

**Testing**: iteration_11 100% pass (13/13 backend pytest + 100% frontend on validated checks).

### Iteration 10 (2026-07-18) — Editorial Asymmetric Bento *(reverted in iteration 11 — user preferred original 3-col layout)*
- **Complete rebuild of `HomeGallery`**: rigid uniform-square grid retired. Now a true CSS-Grid masonry with 12 desktop / 8 tablet / 4 mobile columns, `grid-auto-rows: 8px`, `grid-auto-flow: dense`, and per-tile row-span computed on load via ResizeObserver. Verified 5 distinct column-spans (3, 4, 5, 6, 7) render across 12 tiles — genuine editorial rhythm regardless of source photo ratios.
- **Zero-cropping guarantee**: `.bento-img` uses `object-fit: contain`, `height: auto`, natural aspect-ratio preserved from the source file. No zoom, no chop.
- **16-px watermark safety padding** on every `.bento-inner` — mathematically ensures the studio hologram/watermark at the bottom edge of each photograph is always fully visible.
- **Admin sequence still respected**: featured photos sort by `home_order` ASC (nulls last) before entering the bento, so admin drag/drop in Home Sequence remains the source of truth.
- **Hybrid span algorithm** (`colSpanFor`): pure ratio-driven mapping was collapsing to 2 spans when source photos shared similar ratios; new algorithm anchors specific indices to varied spans + widens ratio buckets → guarantees ≥3 distinct spans on any dataset.
- **Testing**: verified live at 1920×1080 → 5 distinct spans; watermark visible; no cropping; no horizontal overflow at 390×844 mobile.

### Iteration 9 (2026-07-18) — Studio polish batch
- **Homepage sequence DB sync**: `HomeGallery` now sorts featured photos strictly by `home_order` (ASC, nulls last, created_at tiebreaker). Saving the admin sequence invalidates the shared `useGallery` cache so live site updates on next page mount.
- **Aesthetic Grid Assistant**: New side-panel overlay (`[data-testid=aesthetic-assistant-panel]`) launched from the Home Sequence toolbar (`[data-testid=home-seq-assistant-toggle]`). Ships five studio-tested composition rules — alternate scale, break same-category clusters, lead with negative space, give heroes breathing room, front-load hero shots — each with a coloured Do/Avoid mini-grid.
- **Smart Grid Layout (admin-only, save-time)**: New section inside each folder drawer (`[data-testid=smart-layout-section]`). "Apply Smart Layout" runs a one-shot rebalance that (a) deletes exact-duplicate uploads (same image URL) and (b) interleaves the created_at-sorted halves to prevent burst uploads from clustering. Persisted via new endpoint `PUT /api/admin/gallery/folder-order` and honoured by both `/works` and `/gallery` (photos now sort by `folder_order` before `created_at`).
- **Hover prefetch**: Folder cards on `/works` and `/gallery` warm the browser image cache on `onMouseEnter` / `onFocus` / `onTouchStart` via `prefetchImageUrls(urls, 8)`. First few photos in a folder modal load instantly on click.
- **Consultation Modal validation + Other Services**: Field-level validation with per-field toasts (name, phone shape 7–15 digits, email format, pincode ≠ 6 digits). Added "Other Services" as a third option in the Service Type dropdown. Form now uses `noValidate` so custom error messaging surfaces cleanly.
- **WhatsApp cleanup**: `ConsultButton` no longer renders the small green WhatsApp square next to the gold CTA. The channel now lives only inside `ConsultationModal` and `Footer`, per studio directive.
- **Testing**: iteration_9 hit 100% pass (backend pytest 4/4 + all 10 frontend acceptance items).

## Test Credentials
- Admin URL: `/admin/login` (auto-signs in; no credentials required)
- Fallback (still works): `admin@caremanto.com` / `Caremanto@2026`
- Studio notification email (env `STUDIO_NOTIFICATION_EMAIL`): `info@caremanto.solutions` (editable in `/app/backend/.env`)
- **/admin** (six tabs):
   - **Gallery** — CRUD + taxonomy + device uploads + per-photo toggles for Home / Portfolio / Cover.
   - **Portfolio** — NEW single-purpose *Portfolio Feature Manager* view. Filter by category or "Featured Only", toggle any card, bulk feature/un-feature.
   - **Hero · Covers** — NEW *Hero Slideshow Configuration*. Numeric interval seconds input (with 3/4.5/6/8 preset chips) + a filterable multi-checkbox grid of every uploaded photograph, plus the division cover cards.
   - **Videos** — CRUD + device video uploads.
   - **Projects** — CRUD.
   - **Leads** — status + reply + delete.
- **File uploads**: `/api/admin/upload` accepts images and videos, no explicit size cap.
- **Seeded content**: 48 real Google Drive photographs (Portfolio 3 folder), spread across the new taxonomy with 8 auto-set cover images and 14 auto-featured portfolio picks.
- **Startup migration**: legacy sub-category values (`Balcony - Dry Area`, `Office Spaces`, `Retail Design`, `Temple`) auto-renamed to the new schema on boot.

## Test Credentials
- Admin URL: `/admin/login` (auto-signs in; no credentials required)
- Fallback (still works): `admin@caremanto.com` / `Caremanto@2026`
- Studio notification email (env `STUDIO_NOTIFICATION_EMAIL`): `info@caremanto.solutions` (editable in `/app/backend/.env`)

## P1 Backlog (deferred, non-blocking)
1. **Rate limiting / brute-force lockout** on `/api/auth/login` (5 attempts / 15-min lockout).
2. **Public origin restriction** — change `CORS_ORIGINS` from `*` to explicit preview URL before launch.
3. **Password reset flow** for admin (currently passless-login is open — must gate before public launch).
4. **Blogs module** — schema + admin CRUD + `/journal` public route.
5. **Partnerships module** — logos grid + partner detail.
6. **Multi-admin roles** (editor vs super-admin) as the studio scales.
7. **Drag-and-drop reorder** inside each folder drawer.

## P2 Backlog
- Instagram embed of latest posts.
- Press / Awards section on `/studio`.
- Search + tag facets on gallery.
- Analytics events (page views, gallery filter usage, lead conversion).
- Studio-Reel video overlay under the Ken Burns hero.

## Notes
- All uploads now go to Emergent Object Storage (backend: `object-storage`) with local disk fallback (backend: `local`) when the object store is momentarily unreachable.
- Sample projects/photos are flagged with `is_sample=true` in the DB.
- Gallery taxonomy is fixed to 3 top-level categories with the new sub-folder scheme — restructures are handled by the startup migration in `server.py`.
- ⚠️ **Passless login** is currently open — `POST /api/auth/passless-login` grants admin without credentials. Gate this endpoint before public launch.


## Iteration 30–31 — Media Pipeline Overhaul + Stale-Content Fixes (2026-07)
User bugs: (1) site glitches into an older version on network issues/refresh lag; (2) 105 newly uploaded COMMERCIAL photos stuck on skeletons in admin + site.

Root causes found:
- Media: 8–20MB camera originals served raw through the slow object-store proxy (6MB transcode cap skipped them); Pillow encodes ran ON the event loop; GZipMiddleware re-compressed multi-MB images on the loop; no concurrency control → upstream object store returned phantom 404s/502s under browser fan-out (20-40 parallel streams).
- Stale content: no service worker ever existed, but legacy SWs from prior deployments on this domain could persist in the browser; site-settings localStorage cache had no expiry; Divisions cover fallbacks pointed at old hardcoded Google Drive images.

Fixes shipped:
- media_transcoder.py: cap 6MB→64MB, 2560px downscale (MAX_IMAGE_DIM), width ladder 200–2560 with `resolve_width()`, width-aware disk cache keys (`hash@w.fmt`).
- server.py `/api/files/{path}`: cache-FIRST from disk (zero upstream), missing widths DERIVED locally from the cached 2560px derivative (~1s), cold path holds `_IMG_FETCH_SEM(6)`, encodes via `asyncio.to_thread`, honest repr() error logs, `?w=` param support.
- emergent_storage.py: `_UPSTREAM_SEM(6)` + 4-attempt retry/backoff on 5xx AND 404 (upstream lies under load), real status codes in errors.
- SelectiveGZipMiddleware: /api/files + /api/uploads bypass gzip entirely.
- prewarm_media_cache.py: one-off warmer, all 397 images × (full + 7 widths) × (avif + webp) — COMPLETE, 0 failures. Re-runnable; fast path derives from cached full-size.
- thumb.js: `?w=` appended for /api/files/ URLs (admin thumbs now 14KB).
- Divisions.jsx + DEFAULT_COVERS: fallback covers = current uploaded images (not old Google IDs).
- index.js: service-worker kill-switch + Cache Storage purge. useSiteSettings.jsx: 24h TTL on cached settings.
- 7 dead gallery records (July uploads, objects confirmed gone via gentle audit) deleted. 60+ "missing" objects claimed under load were PHANTOM 404s — verified alive, NOT deleted.

Verified (iteration_31, 100% pass): Office spaces folder 16/16 images load, lightbox navigation renders, 30-way concurrent burst → 40/40 HTTP 200 (was 60% 404 + 20% 502), admin thumbnails load, Divisions covers current.

Known platform note: the preview ingress rewrites Cache-Control on /api/files to no-store (backend sends `public, max-age=31536000, immutable` — confirmed via localhost). Not fixable from app code; server-side disk cache keeps repeat loads ~1s regardless.
Deferred nits: lightbox counter shows page count (05/15) not folder count (05/108); non-browser clients without Accept: avif/webp get the full original (?w= ignored).
## Iteration 29 — Twilio WhatsApp Integration (2026-07)
- User request: "Add the Twilio integration to my app." Choices: WhatsApp messaging (not SMS), business alert + client confirmation per enquiry, hook into the existing ConsultationModal lead form (no duplicate form). File & media storage task DROPPED per user.
- New module `backend/whatsapp_notify.py`: `notify_new_lead(lead)` sends (1) studio alert to `STUDIO_WHATSAPP_TO` and (2) client confirmation to the lead's phone, via Twilio Programmable WhatsApp (`client.messages.create`, `whatsapp:`-prefixed addresses). `to_e164()` normalises Indian numbers (10-digit → +91, strips trunk 0).
- Config-gated: empty `TWILIO_ACCOUNT_SID`/`TWILIO_AUTH_TOKEN` in `backend/.env` = fully inert, email-only behaviour preserved. Send results (`queued:<sid>` / `failed:<reason>`) stored on the lead doc under `whatsapp`. Handles Twilio errors 63015 (recipient not joined sandbox), 63016 (outside 24h window), 21607 (unapproved sender). Twilio SDK is sync — wrapped in `asyncio.to_thread`.
- New endpoint: `GET /api/admin/integrations/twilio` (auth) → {configured, from, studio_to}. Admin Leads slide-over shows a status pill (`data-testid="twilio-status-pill"`): "WhatsApp · Active" (gold) or "Setup needed" (muted).
- `.env` keys added (EMPTY, awaiting user): TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN; defaults TWILIO_WHATSAPP_FROM=whatsapp:+14155238886 (sandbox), STUDIO_WHATSAPP_TO=whatsapp:+919595944417.
- Deps: twilio==9.12.0 added to requirements.txt. Tests: /app/backend/tests/test_whatsapp_notify.py (6 unit tests) + testing agent's test_twilio_integration.py.
- Testing (iteration_29.json): 100% backend + frontend. Verified: lead submit 200 inert mode, status endpoint (auth-guarded, 401 unauthenticated), admin pill "Setup needed", graceful failure with invalid creds (HTTP 200 preserved, whatsapp:failed:twilio-20003 recorded in DB), test leads cleaned up.
- PENDING (user action): create Twilio account → paste SID/Auth Token into backend/.env → join sandbox from studio + test numbers ("join <keyword>" to +1 415 523 8886). Sandbox = testing only; production needs a registered WhatsApp sender (Twilio Self Sign-up) + approved templates for business-initiated messages.

## Iteration 32 — USP Block + FAQ Modal (2026-12, agentic edits)
- Manifesto.jsx: added "Our Promise — The Caremanto USP" block after the four chapters — serif statement ("Beautiful rooms are common. A studio you can trust is not.") + 4 cards: Trust, Transparency, Integrity, Timely Commitments (data-testid="manifesto-usp", usp-trust/transparency/integrity/timely-commitments).
- FaqModal.jsx (NEW): full-screen luxury FAQ overlay with 30 interior/renovation Q&As in 6 groups (Getting Started, Budget & Transparency, Timelines & Commitments, Materials & Quality, Restoration & Renovation, Payments & Handover). Accordion single-open, Framer Motion entrance, Esc/backdrop close, body scroll-lock. data-testids: faq-modal, faq-close, faq-question-01..30, faq-answer-01..30.
- Footer.jsx: FAQ item is now a button (data-testid="footer-faq") that opens FaqModal (previously a Link to /faq placeholder). Modal mounted inside footer component.
- Verified via screenshots: USP block renders; modal opens with 30 questions, accordion expands, Esc closes; desktop panel height capped (max-h), mobile full-screen. Frontend-only change; no backend impact.

## Iteration 33 — USP Refinement (2026-12, agentic edits)
- Manifesto.jsx: "A studio you can trust is not." → "A company you can trust is not." (user: it's a company, not a studio).
- USP values restyled from cramped 2×2 hairline grid to an editorial numbered list (01–04, divide-y hairlines, gold serif titles, hover tint) — fixes "out of proportion" complaint. Verified desktop + 375px mobile via screenshot.

## Iteration 34 — Approach Page Spacing (2026-12, agentic edit)
- ApproachPage.jsx: tightened step rhythm — container mt-20/md:mt-28 → mt-16/md:mt-20, space-y-24/md:space-y-32 → space-y-12/md:space-y-14, step hairline mt-16 → mt-8/md:mt-10. Step-to-step distance now ~177px (was ~290px+). Verified desktop + 375px mobile.

## Iteration 35 — Studio Page Image + Stats (2026-12, agentic edits)
- StudioPage.jsx: story image swapped from Pexels stock to an original library photo (RESIDENTIAL dining nook, object-storage a0155177…jpeg?w=800, watermark visible). Stats updated: 700+ → 300+ Renovations Delivered, 12 → 6 Cities (2018 Est. unchanged). Verified via screenshot.

## Iteration 36 — Projects Admin: Full Content Editing (2026-12)
- User could not change project cover images / write-up from admin (Grid Layouts → Projects). Backend CRUD was fine (verified PUT 200) — the gap was UX: cover was a raw URL text field.
- AdminProjects.jsx editor now has: live cover preview, "Upload from device" (POST /api/admin/upload), "Choose from library" modal (540 gallery photos, category filter, 48-per-page "Show more" pagination), URL field, Clear; "+ Add from library" appends to additional images. Title/story/location/year all editable; Save → PUT /admin/projects/{id}.
- data-testids: project-title, project-story, project-cover-preview/-url/-upload/-library, project-images-textarea/-library, library-modal, library-filter, library-pick-*, library-show-more, admin-edit-project-*.
- Fixed striped-rendering artifact in mass-image grids: canvas pixel check proved decoded data was perfect (banding 0) — headless compositor artifact under ~100+ simultaneous AVIF decodes. Capped grids at 48 with Show more + thumbUrl(?w=300) in AdminProjects picker AND AdminCovers hero grid.
- NOTE: during testing, sample project "The Marble Enfilade" (aafde247) cover/story were modified then cover restored to original Google URL; story now "A study in veined marble and quiet light — enfilade rooms composed around proportion and restraint."

## Iteration 37 — HEIC Covers + FeaturedWorks Fix (2026-12)
- User: Featured Works cover images "not uploading / not visible". Root cause: covers uploaded as .HEIC (iPhone) — content-type image/heic wasn't in the transcodable set, so raw HEIC was served and browsers can't render HEIC. A 25MB JPEG cover also played a role (slow cold first-view).
- Fix: installed pillow-heif==1.9.0 (+pillow 13.0.0), register_heif_opener() in media_transcoder.py, added image/heic + image/heif to _TRANSCODABLE_MIMES. HEIC now transcodes to AVIF (verified: .heic → 483KB AVIF 2560px). requirements.txt updated.
- Verified 25MB uploads work fine (2.2s) — no ingress limit issue. New covers pre-warmed into cache (13db3f60 jpeg 16 variants, c1bc907d heic 10 variants + others). FeaturedWorks screenshot: 3/3 covers render, incl. both HEIC covers.
- Note: user renamed sample project to "Baked in Bombay" via the new admin editor — their edits are live.

## Iteration 38 — Transformation Story (Before/After) on Project Pages (2026-12)
- User sent 5 BEFORE photos of a century-old property (night exterior, tape-measure survey, gutted corridor, blue back room, debris) to build a 1-page transformation story; AFTER photos arrive in their next message.
- Models: ProjectIn/Project gained before_images[] + after_images[]. Target project: 68c34b0e "The Saffron Crest" (user had repurposed the old "Brick Almanac" card hours earlier — my first PUT clobbered it, immediately restored with their data + before set attached).
- ProjectDetailPage.jsx: new "The Transformation" section (data-testid="transformation") — narrative lede (3 paragraphs), Chapter I "The Space We Found" (before grid, desaturated documentary treatment, BEFORE · 01.. captions), gold divider "Then — months of quiet, deliberate work", Chapter II "The Return" (after grid, or elegant "after photographs are being framed" placeholder when empty). Section renders only when before/after images exist.
- AdminProjects.jsx: Before/After textarea fields + Add-from-library for each (libraryFor: cover|gallery|before|after).
- CAUGHT BUG: two uploads in a batch returned wrong content (uploaded during a uvicorn hot-reload from a concurrent code edit). Verified each file individually after re-upload — all 5 now correct (382d0afd ext webp, b1ca3b48 tape webp, db594b71 corridor jpg, d510148e blue webp, 8870ee98 debris jpg). Lesson: never batch uploads while editing backend code.
- TODO (next user message): upload 5 AFTER photos → set after_images on project 68c34b0e; consider updating cover_image to an after shot.

## Iteration 39 — Transformation Story Completed: Baked in Bombay (2026-12)
- User sent 5 AFTER photos (Baked in Bombay café — mint doors, floral murals, marble tables, rattan pendants, night façade with signage). Uploaded one-at-a-time with per-file content verification (all 5 OK). Narrative order: façade night, entrance doors, wide interior, espresso bar, table detail.
- KEY CORRECTION: the transformation belongs to project 39697e51 "Baked in Bombay" (Hospitality) — user had renamed project ids since iteration 38 (aafde247 is now "Vana Oasis"). Moved before_images from Saffron Crest → (briefly Vana Oasis) → finally Baked in Bombay. Saffron Crest & Vana Oasis restored clean (before/after empty). Vana Oasis story was clobbered mid-moves; reconstructed as "A residence composed as a quiet oasis — filtered light, greenery and calm." — DISCLOSED to user, editable via admin.
- Baked in Bombay: story lede set ("A shuttered corner shop on a quiet Mumbai lane, reborn as Baked in Bombay…"), 5 before + 5 after attached, stock Pexels gallery image REMOVED per user request ("does not belong here").
- ProjectDetailPage.jsx: added Chapter III — Side by Side (data-testid="transformation-pairs", pair-1..5): before/after photo pairs side-by-side with gold circular → seam marker, BEFORE/AFTER chips, before halves desaturated. Full page flow: hero → Studio Notes lede → Ch I before grid → gold divider → Ch II after grid → Ch III pairs → Related.
- NOTE: other projects still have stock Pexels covers/gallery images (Atelier 33685863, Saffron Crest 7389533 gallery, Adaptive Reuse 31500951, Facade No.07 unsplash) — user can now replace via admin cover picker; only remove if asked.

## Iteration 40 — Magazine-Style Story + Storage Durability (2026-12)
- User: rebuild the project write-up as a magazine page — text and pictures interwoven, NO separate before/after sections.
- ProjectDetailPage.jsx: Transformation section rewritten as a flowing magazine feature (data-testid="story-article"): drop cap, paragraphs with floated Fig components (md:float-left/right, w-46%, BEFORE desaturated with caption chips), pull quote, full-width reveal (story-feature), 2-up detail weave (story-details), sign-off. Fig component defined locally; B/A aliases map before_images/after_images by index (bounds-checked).
- 3 new after photos uploaded+verified (seating LED wall, wash corner, counter quote wall). Two were baked sideways (no EXIF) — rotated via PIL transpose (ROTATE_270) and re-uploaded: seating=1e57748251c4453d9a050d8a31595f7d.webp, wash=2239cebd842240618245479f4f9bffec.webp.
- ⚠️ STORAGE LOSS EVENT: pod restart overnight → yesterday's 5 after uploads (facade 8f92a53c, doors 59777da6, wide b689bbd9, bar ef847a11, detail d864f4ab) now 404 upstream AND nothing was cached for them (webps served raw pre-webp-transcode; /tmp wiped; artifact links expired). USER MUST RE-SEND the 5 afters. On re-send restore order: [facade, doors, wide, bar, seating, counter, wash, detail].
- DURABILITY FIX: uploads now mirror originals to /app/backend/uploads_originals/ (persists); /api/files falls back to the mirror on upstream failure (verified: X-Caremanto-Source: local-mirror, 200 AVIF). media_transcoder: image/webp added to transcodable mimes. prewarm now scans before_images/after_images too.
- Baked in Bombay (39697e51) currently: 5 before + 3 after (seating, counter, wash), story lede set, stock gallery image removed. 8/8 article images load, 0 broken (verified).

## Iteration 41 — Magazine Story Builder (CMS for project articles) (2026-12)
- User: "make provisions to edit contents [texts and images] of the project sections in admin… write around pictures as in the current layout."
- Backend: ProjectIn/Project gained `story_blocks: List[dict]` (block types: paragraph {text, drop_cap}, image {image, side, caption, kind BEFORE/AFTER}, pullquote {text}, feature {image, caption}, pair {image, image2, caption, caption2, kind}).
- ProjectDetailPage.jsx: renders story_blocks when present (floats, pull quote, full-bleed lg:-mx-[18%], pairs, sign-off auto-appended); falls back to the built-in compiled article otherwise. Section condition includes story_blocks.
- AdminProjects.jsx: "Magazine Story" builder in the project editor (data-testid="story-builder"): add paragraph/image/pullquote/full-width/pair, per-block edit (textarea, library image picker via openLibraryForBlock, side+kind selects, captions), move up/down, delete. Save payload now ALSO sends before_images/after_images/story_blocks (previously dropped on save — silent data-loss bug fixed).
- Baked in Bombay seeded with 17 blocks replicating the existing article pixel-for-pixel (8 paras, 5 before figs, 2 after figs, pull quote, feature). Verified: public page identical (8/8 imgs), admin builder renders 17 blocks, round-trip save persisted + reverted test edit.
- prewarm_media_cache.py now also scans story_blocks JSON for /api/files/ URLs.
- Also (agentic edit): Manifesto USP overline "Our Promise — The Caremanto USP" → "Our Promise — USP".
- NOTED: user set Baked in Bombay cover to the café façade photo themselves via the cover picker.

---

## 2026-12-04 — Brand Associations strip (home page)

- Added `frontend/src/components/BrandAssociations.jsx`: an editorial "In Association With" section placed on the home page directly before `Testimonials`.
- Eight brand logos (Kohler, Jaquar, Roff, Pidilite, Johnson, Kajaria, Asian Paints, GM Modular) fetched from official sources (Wikimedia Commons / brand websites), converted to transparent PNGs, uploaded via `/api/admin/upload` into the site's own media pipeline, and served via `/api/files/caremanto/uploads/...?w=400`.
- Rendered as a hairline-bordered 2×4 grid (2 columns on mobile, 4 on desktop) in the site's cream/ink palette; logos are grayscale at 60% opacity and return to full colour on hover. No other home-page element touched.
- Verified at 1366/768/375 px: all 8 logos load (naturalWidth > 0), section order is Brand Associations → Testimonials.

---

## 2026-12-04 (update) — Brand Carousel replaces static grid

- `frontend/src/components/BrandAssociations.jsx` is now an auto-sliding brand carousel (component name kept for stability): one logo at a time in a rounded dark-navy `#050b2e` card, heading "Trusted by Leading Brands", slides every 2.5s (500ms transition), pauses on hover/touch, no arrows/dots, `object-contain` keeps original aspect ratios.
- Placement moved on HomePage: now renders after `Testimonials` and the closing quote strip, directly above the Footer. All 8 real brand logos (uploaded to the site's own media pipeline) are kept.
- Manifesto: the "USP" label was removed from the overline — now reads "Our Promise".
- Verified at 1366 & 375 px: carousel auto-advances, logos legible on dark card, section order correct (Testimonials → quote → carousel → footer).

---

## 2026-12-04 (update 2) — Brand carousel: logo swaps + 5 new brands (13 total)

- Replaced 5 logos in the "Trusted by Leading Brands" carousel with user-provided images: Kohler (white wordmark on black, trimmed), Jaquar, Roff (red Roff with tile-croc mascot), Johnson (Johnson Tiles), Kajaria.
- Added 5 new brands from user uploads: NITCO (white on black), AGL (Asian Granito, red block), Specta (Quartz Surfaces, gold/dark), Legrand, Polycab — all cropped to the logo and uploaded via the media pipeline.
- Carousel now cycles 13 brands every 2.5s on the dark-navy card above the footer; all images verified loading (naturalWidth > 0) on desktop.

---

## 2026-12-04 (update 3) — 5 more brands (18 total)

- Added 5 more user-supplied brand logos to the "Trusted by Leading Brands" carousel: Häfele, Astral (Adhesives, on its blue block), Elica, Faber, Crompton — all cropped to the mark and served via the media pipeline.
- Carousel now cycles 18 brands every 2.5s above the footer; all images verified loading on desktop.

---

## 2026-12-04 (update 4) — Jaquar & Roff logos swapped

- Replaced the Jaquar and Roff logos in the "Trusted by Leading Brands" carousel with the user's own images: Jaquar (teal wordmark + BATHROOM, white bg) and Roff (red wordmark + full croc mascot + "TILE & STONE FIXING SOLUTIONS"). Both cropped to the mark and served via the media pipeline; verified loading in the carousel.

---

## 2026-12-04 (update 5) — 5 more brands (23 total)

- Added 5 more user-supplied brand logos to the "Trusted by Leading Brands" carousel: Stanley (Makers Of Beautiful), Daikin, General, Mitsubishi Electric, UltraTech Cement (on its yellow block) — all cropped to the mark and served via the media pipeline.
- Carousel now cycles 23 brands every 2.5s above the footer; all images verified loading on desktop.

---

## 2026-12-04 (update 6) — Carousel card recoloured to site cream

- Changed the "Trusted by Leading Brands" carousel card from dark-navy `#050b2e` to the site's cream `bg-[var(--bg-1)]` with a hairline `border-[var(--line)]`; heading switched from white sans to the site's italic serif in `text-[var(--ink)]/90`. All 23 brand logos now sit on the soft cream and read clearly; carousel still slides every 2.5s and pauses on hover/touch. Verified at desktop & mobile.

---

## 2026-12-04 (update 7) — Carousel card switched to soft black

- Changed the "Trusted by Leading Brands" carousel card background from cream to soft black `#141414`, heading to warm off-white `#f2ede4` (kept the italic serif). All 23 logos read clearly against the black; carousel still slides every 2.5s and pauses on hover/touch. Verified at desktop & mobile.

---

## 2026-12-04 (update 8) — Admin login with ID + password

- The admin sign-in page (`/admin/login`) now asks for an ID + password (the old auto / password-free entry was replaced).
- Backend `/auth/login` accepts either an email or a plain username in the `email` field (`LoginIn.email` changed from `EmailStr` to `str`; lookup falls back to a `username` match).
- Seeded a new admin account: ID `nish_caremanto`, password `Caremanto26` (role admin, name "Nish"). The dashboard greeting now shows the friendly name ("Signed in as Nish") instead of a raw email.
- Verified: sign-in with the new ID+password lands on the admin dashboard; a wrong password returns "Invalid credentials". The legacy `admin@caremanto.com` / `Caremanto@2026` still works as a fallback.

---

## 2026-12-04 (update 9) — Change password in-app

- Added `POST /api/auth/change-password`: verifies the current password (bcrypt), enforces a 6-char minimum on the new one, re-hashes and stores it. Session token stays valid after the change.
- New `AdminChangePassword` panel (current / new / confirm) mounted under Admin → Text Customization → "Account" sub-tab; shows a success toast and inline errors (wrong current, mismatch).
- Verified end-to-end: API round-trip (change → login with new → old rejected → wrong-current rejected) and UI (form change to TempPass99 + toast, then reverted). Password back to `Caremanto26`.

---

## 2026-12-08 — SEO repointed to www.caremanto.com (new custom domain)

- Re-pointed every absolute-URL SEO surface from the old domain `caremanto.in` to the new production domain `www.caremanto.com`: static `<head>` canonical, `og:url`, `og:image`, `twitter:image`, and all JSON-LD (`url`, `image`, `@id`, `logo`) in `frontend/public/index.html`; per-route canonicals via the `<Head>` component (Home, Works, Gallery, Studio, Approach, Contact, Editorial, Portfolio); `Sitemap:` in `frontend/public/robots.txt`; every `<loc>` in `frontend/public/sitemap.xml`; and the backend `PUBLIC_SITE_URL` fallback used by `/api/sitemap.xml` + `/api/robots.txt`.
- Contact email unified to `care@caremanto.com` (backend seed, `src/lib/studio.js`, AdminSEOManager placeholder, JSON-LD).
- robots.txt now carries an explicit search+AI crawler group (Googlebot, Bingbot, GPTBot, OAI-SearchBot, ChatGPT-User, ClaudeBot/Claude-SearchBot, PerplexityBot, Google-Extended, Applebot(+Extended), meta-externalagent, facebookexternalhit, Twitterbot, Amazonbot, CCBot) each with `Allow: /` + `Disallow: /api/`.
- Added `frontend/public/llms.txt` (site summary + key pages for AI answer engines).
- Added favicon set (`favicon.ico`, `favicon-16/32.png`, `apple-touch-icon.png`) from the Caremanto logo.
- Improved `<noscript>` to a real content fallback (brand heading + description + NAP) instead of "enable JavaScript".
- `og:image`/`twitter:image` replaced from a Google Drive link to a self-hosted 1200×630 crop served via the site's own media pipeline (`/api/files/...a028cbb15b52483aa49c13b3a2327505.jpg`); dimensions corrected to 1200×630.
- Removed old-domain dependency: the four StudioPage team photos were downloaded from caremanto.in and re-hosted via the media pipeline; a hardcoded preview host in StudioPage and two preview fallbacks in Divisions.jsx were converted to relative `/api/...` paths so they work on the live domain.
- Verified in preview: static head carries the new canonical/OG/Twitter; `/robots.txt`, `/sitemap.xml`, `/llms.txt` serve real content (not the SPA shell); app renders with no console errors. (Per SEO skill: takes effect on the live domain only after the next Deploy; then enable the "Search Engine Crawling & Optimisation" toggle and verify on www.caremanto.com.)

---

## 2026-12-08 (update 10) — Fix "old logo flashes for a split second" on load/refresh

- Root cause: `Nav.jsx` `BrandMark` rendered a placeholder CM-monogram SVG on first paint, then asynchronously probed `/caremanto-logo.(svg|png)` and swapped to the real logo once it loaded — that swap read as an "old logo glitch". (Not a service-worker/cache issue: `index.js` already clears SWs/caches, and the logo is a static file, not settings-driven.)
- Fix: `BrandMark` now renders the real `/caremanto-logo.png` directly from the first frame (no probe, no placeholder, no swap). Removed the now-unused `CMLogo` import and the `.nav-over-hero .cm-logo-color` CSS rule; added `<link rel="preload" as="image">` for the logo so it's available at first paint. The existing hero `invert(1)` filter on the brand img is unchanged.
- Verified: brand img resolves to `/caremanto-logo.png` (512px, complete) on first load and after reload; page renders with no console errors. (Takes effect on caremanto.com after the next Deploy; if the old logo still flashes on a repeat visit, a one-time hard-refresh clears the browser's cached old file.)

---

## 2026-12-08 (update 11) — Editorial pages standalone + Insights greyed out

- EditorialPage: removed the lateral "In this section" aside (and the now-unused SIBLING_LINKS), so each editorial page (About sub-pages, FAQ) stands on its own and is reached only from the Footer. Body is now single-column.
- Footer "Insights" section greyed out / made non-clickable: its items (Articles, Blogs, News, Guidance) are inert spans (no <Link>), dimmed, with a small "Soon" tag — nothing in the section opens until content is published.
- Insights routes unpublished: `/insights` and `/insights/:section` in App.js now `<Navigate to="/" replace />`, so any Insights URL bounces Home. (The Insights* preset exports remain in EditorialPage.jsx for easy re-enable later.)
- Verified: /about/team renders with no aside; /insights/articles redirects to /; footer Insights items are spans (not links). Compiles with no errors. (Takes effect on caremanto.com after the next Deploy.)

---

## 2026-12-08 (update 12) — Mobile broken-image resilience (hero + cards)

- Root cause of "images broken on phone/tablet but fine on desktop": on mobile networks the Hero slideshow fans out many heavy 1800px Google-Drive fetches that abort/timeout → broken-image "?" tiles; some grid cards used a raw <img> with no error fallback so failures showed the browser icon. (Note: the report is on PRODUCTION caremanto.com — these code fixes land there on the next Deploy; the shared code is verified working in preview.)
- Fixes (code, preview):
  • Hero: on viewports < 768px the rotation is capped to the first 3 slides (fewer heavy parallel fetches); each slide tracks its own failure via onError and is hidden instead of showing a broken icon; first slide uses fetchPriority="high".
  • FeaturedWorks project cards switched from raw <img> to the resilient <SmartImage> (fade-in on load, graceful placeholder on error, no layout shift).
  • Gallery/Works already used SmartImage; PhotoTile already hides on error.
- Verified in preview: app serves 200; a Google-Drive hero image returns JPEG (~782KB) with a Safari-like Accept; the /api/files transcoder returns WebP for Safari (no-avif) and AVIF for Chrome. (Production image-serving health [object-store key, cold transcode on the live pod] is separate and needs the deployer/RCA if images still fail on caremanto.com after redeploy.)

### Testing (iteration_32) — mobile broken-image fix VERIFIED
- testing_agent confirmed: ZERO broken images on mobile home (0/44), mobile gallery (0/6), mobile works (0/6), desktop home (0/60). Hero slideshow renders on both mobile & desktop. Fix works in PREVIEW.
- Also fixed a React console warning: renamed a lowercase `fetchpriority` → `fetchPriority` in Nav.jsx (logo img). Production fix lands on next Deploy.

---

## 2026-12-10 — Mobile UX optimisation pass

- Goal: a large share of visitors are on mobile. Reviewed the app at 390×844 (phone) and 820×1180 (tablet) and applied targeted mobile ergonomics (no layout redesign — the site was already responsive).
- Fixes:
  • **iOS input zoom**: form controls forced to ≥16px on touch devices (`@media (pointer: coarse)`), so Safari no longer auto-zooms into fields and leaves the page zoomed.
  • **Tap flash removed**: `-webkit-tap-highlight-color: transparent` globally.
  • **Horizontal overflow lock**: `overflow-x: hidden` now on both `html` and `body` (some mobile browsers overflow at the <html> level).
  • **Momentum scrolling**: `-webkit-overflow-scrolling: touch` on scroll regions.
  • **Mobile nav drawer**: made scrollable (`max-h-[calc(100svh-72px)] overflow-y-auto scroll-touch`) and compacted, so every menu item is reachable on short phone screens; drawer link labels bumped to 13px and sub-item tap targets to py-2.5/text-13px for easier tapping.
- Verified: at 390×844 the hero, mobile menu (top + scrolled to bottom), mid-page gallery and project cards all render cleanly with no horizontal scroll; menu scrolls to reveal all items; tablet hero fine. Compiles with no errors. (Takes effect on caremanto.com after the next Deploy.)

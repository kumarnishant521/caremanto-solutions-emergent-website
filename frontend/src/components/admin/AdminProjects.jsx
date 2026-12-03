import { useEffect, useMemo, useState } from "react";
import { api, NAV_CATEGORIES } from "../../lib/api";
import { thumbUrl } from "../../lib/thumb";
import { toast } from "sonner";

const BACKEND = process.env.REACT_APP_BACKEND_URL;

const EMPTY = {
  title: "", category: "interiors", subcategory: "Residential",
  location: "", year: "", story: "", cover_image: "", images: [],
  before_images: [], after_images: [],
  featured: false, is_sample: false,
};

export default function AdminProjects() {
  const [projects, setProjects] = useState([]);
  const [editing, setEditing] = useState(null); // project id or 'new'
  const [form, setForm] = useState(EMPTY);
  const [loading, setLoading] = useState(true);
  const [photos, setPhotos] = useState([]);
  const [libraryFor, setLibraryFor] = useState(null); // 'cover' | 'gallery' | null
  const [libraryCat, setLibraryCat] = useState("ALL");
  const [libraryLimit, setLibraryLimit] = useState(48);
  const [uploading, setUploading] = useState(false);

  const load = () => {
    setLoading(true);
    api.get("/projects").then((r) => setProjects(r.data)).finally(() => setLoading(false));
  };
  useEffect(() => { load(); }, []);
  useEffect(() => { api.get("/gallery").then((r) => setPhotos(r.data || [])).catch(() => {}); }, []);

  const startNew = () => { setForm(EMPTY); setEditing("new"); };
  const startEdit = (p) => {
    setForm({ ...EMPTY, ...p });
    setEditing(p.id);
  };
  const cancel = () => { setEditing(null); setForm(EMPTY); setLibraryFor(null); };

  // Upload a file straight into the media library and use it as the cover.
  const uploadCover = async (e) => {
    const f = e.target.files?.[0];
    if (!f) return;
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("file", f);
      const r = await api.post("/admin/upload", fd, { headers: { "Content-Type": "multipart/form-data" } });
      setForm((p) => ({ ...p, cover_image: `${BACKEND}${r.data.url}` }));
      toast.success("Cover uploaded.");
    } catch { toast.error("Upload failed."); }
    finally { setUploading(false); e.target.value = ""; }
  };

  const pickFromLibrary = (url) => {
    if (libraryFor === "cover") {
      setForm((p) => ({ ...p, cover_image: url }));
    } else if (libraryFor === "gallery") {
      setForm((p) => ({ ...p, images: [...(p.images || []), url] }));
    } else if (libraryFor === "before") {
      setForm((p) => ({ ...p, before_images: [...(p.before_images || []), url] }));
    } else if (libraryFor === "after") {
      setForm((p) => ({ ...p, after_images: [...(p.after_images || []), url] }));
    }
    setLibraryFor(null);
  };

  const openLibrary = (target) => {
    setLibraryCat("ALL");
    setLibraryLimit(48);
    setLibraryFor(target);
  };

  const libraryPhotos = useMemo(() => {
    if (libraryCat === "ALL") return photos;
    return photos.filter((p) => p.category === libraryCat);
  }, [photos, libraryCat]);

  const save = async () => {
    if (!form.title || !form.cover_image) return toast.error("Title and cover image are required.");
    const payload = {
      title: form.title, category: form.category, subcategory: form.subcategory,
      location: form.location || "", year: form.year || "", story: form.story || "",
      cover_image: form.cover_image, images: form.images || [],
      featured: !!form.featured, is_sample: !!form.is_sample,
    };
    try {
      if (editing === "new") {
        await api.post("/admin/projects", payload);
        toast.success("Project created.");
      } else {
        await api.put(`/admin/projects/${editing}`, payload);
        toast.success("Project updated.");
      }
      cancel(); load();
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Save failed.");
    }
  };

  const remove = async (id) => {
    if (!window.confirm("Delete this project?")) return;
    try {
      await api.delete(`/admin/projects/${id}`);
      toast.success("Project deleted.");
      load();
    } catch { toast.error("Delete failed."); }
  };

  const subOptions =
    form.category === "interiors" ? NAV_CATEGORIES.interiors.items : NAV_CATEGORIES.restoration.items;

  return (
    <section>
      <div className="flex items-center justify-between mb-6">
        <h2 className="font-serif text-[32px]">Projects <span className="text-[var(--muted)] text-[16px]">({projects.length})</span></h2>
        <button data-testid="admin-new-project" onClick={startNew} className="admin-btn">+ New Project</button>
      </div>

      {editing && (
        <div className="admin-card p-6 md:p-8 mb-10">
          <div className="flex items-center justify-between mb-6">
            <h3 className="font-serif text-[24px]">{editing === "new" ? "New Project" : "Edit Project"}</h3>
            <button onClick={cancel} className="admin-btn ghost">Cancel</button>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <Field label="Title *"><input className="admin-input" data-testid="project-title" value={form.title} onChange={(e)=>setForm({...form,title:e.target.value})}/></Field>
            <Field label="Category">
              <select className="admin-input" value={form.category} onChange={(e)=>{
                const cat = e.target.value;
                const subs = cat === "interiors" ? NAV_CATEGORIES.interiors.items : NAV_CATEGORIES.restoration.items;
                setForm({...form, category: cat, subcategory: subs[0]});
              }}>
                <option value="interiors">Interiors</option>
                <option value="restoration">Restoration & Renovation</option>
              </select>
            </Field>
            <Field label="Sub-practice">
              <select className="admin-input" value={form.subcategory} onChange={(e)=>setForm({...form,subcategory:e.target.value})}>
                {subOptions.map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
            </Field>
            <Field label="Location"><input className="admin-input" value={form.location} onChange={(e)=>setForm({...form,location:e.target.value})}/></Field>
            <Field label="Year"><input className="admin-input" value={form.year} onChange={(e)=>setForm({...form,year:e.target.value})}/></Field>
            <Field label="Cover Image *" span>
              <div className="grid grid-cols-1 md:grid-cols-[220px_1fr] gap-4 items-start">
                <div className="aspect-[4/3] overflow-hidden bg-[var(--bg-2)] border border-[var(--line)]" data-testid="project-cover-preview">
                  {form.cover_image
                    ? <img src={form.cover_image} alt="Cover preview" className="w-full h-full object-cover"/>
                    : <div className="w-full h-full flex items-center justify-center text-[11px] tracking-widest uppercase text-[var(--muted)]">No cover</div>}
                </div>
                <div>
                  <input
                    className="admin-input"
                    value={form.cover_image}
                    onChange={(e)=>setForm({...form,cover_image:e.target.value})}
                    placeholder="https://…"
                    data-testid="project-cover-url"
                  />
                  <div className="mt-3 flex flex-wrap items-center gap-3">
                    <label className={`admin-btn ghost cursor-pointer ${uploading ? "opacity-50 pointer-events-none" : ""}`}>
                      {uploading ? "Uploading…" : "Upload from device"}
                      <input type="file" accept="image/*" onChange={uploadCover} style={{ display: "none" }} data-testid="project-cover-upload"/>
                    </label>
                    <button type="button" onClick={() => openLibrary("cover")} className="admin-btn ghost" data-testid="project-cover-library">
                      Choose from library
                    </button>
                    {form.cover_image && (
                      <button type="button" onClick={() => setForm({...form, cover_image: ""})} className="admin-btn danger">Clear</button>
                    )}
                  </div>
                </div>
              </div>
            </Field>
            <Field label="Additional Image URLs (one per line)" span>
              <textarea
                className="admin-input"
                rows={4}
                data-testid="project-images-textarea"
                value={(form.images || []).join("\n")}
                onChange={(e)=>setForm({...form,images:e.target.value.split("\n").map(s=>s.trim()).filter(Boolean)})}
              />
              <div className="mt-3">
                <button type="button" onClick={() => openLibrary("gallery")} className="admin-btn ghost" data-testid="project-images-library">
                  + Add from library
                </button>
              </div>
            </Field>
            <Field label="Before Photos — transformation chapter (one URL per line)" span>
              <textarea
                className="admin-input"
                rows={3}
                data-testid="project-before-textarea"
                value={(form.before_images || []).join("\n")}
                onChange={(e)=>setForm({...form,before_images:e.target.value.split("\n").map(s=>s.trim()).filter(Boolean)})}
              />
              <div className="mt-3">
                <button type="button" onClick={() => openLibrary("before")} className="admin-btn ghost" data-testid="project-before-library">
                  + Add from library
                </button>
              </div>
            </Field>
            <Field label="After Photos — transformation chapter (one URL per line)" span>
              <textarea
                className="admin-input"
                rows={3}
                data-testid="project-after-textarea"
                value={(form.after_images || []).join("\n")}
                onChange={(e)=>setForm({...form,after_images:e.target.value.split("\n").map(s=>s.trim()).filter(Boolean)})}
              />
              <div className="mt-3">
                <button type="button" onClick={() => openLibrary("after")} className="admin-btn ghost" data-testid="project-after-library">
                  + Add from library
                </button>
              </div>
            </Field>
            <Field label="Story / Description" span>
              <textarea className="admin-input" rows={4} data-testid="project-story" value={form.story} onChange={(e)=>setForm({...form,story:e.target.value})}/>
            </Field>
            <label className="flex items-center gap-3 text-[13px]">
              <input type="checkbox" checked={!!form.featured} onChange={(e)=>setForm({...form,featured:e.target.checked})}/>
              Featured on Home
            </label>
            <label className="flex items-center gap-3 text-[13px]">
              <input type="checkbox" checked={!!form.is_sample} onChange={(e)=>setForm({...form,is_sample:e.target.checked})}/>
              Mark as sample / placeholder
            </label>
          </div>
          <div className="mt-8 flex items-center gap-3">
            <button data-testid="admin-save-project" onClick={save} className="admin-btn">Save Project</button>
            <button onClick={cancel} className="admin-btn ghost">Cancel</button>
          </div>
        </div>
      )}

      {loading ? (
        <div className="py-16 text-center overline text-[var(--muted)]">Loading…</div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
          {projects.map((p) => (
            <div key={p.id} className="admin-card p-4 flex flex-col" data-testid={`admin-project-${p.id}`}>
              <div className="aspect-[4/3] overflow-hidden mb-4 bg-[var(--bg-2)]">
                <img src={p.cover_image} alt={p.title} className="w-full h-full object-cover"/>
              </div>
              <div className="overline text-[10px] text-[var(--gold)] mb-1">
                {p.category === "interiors" ? "Interiors" : "Restoration"} · {p.subcategory}
                {p.featured && <span className="ml-2 text-[var(--ink)]">★ Featured</span>}
                {p.is_sample && <span className="ml-2 text-[var(--muted)]">· sample</span>}
              </div>
              <div className="font-serif text-[20px] leading-tight mb-1">{p.title}</div>
              <div className="text-[12px] text-[var(--muted)] mb-4">{p.location}{p.location && p.year ? " · " : ""}{p.year}</div>
              <div className="mt-auto flex gap-2">
                <button onClick={() => startEdit(p)} className="admin-btn ghost flex-1" data-testid={`admin-edit-project-${p.id}`}>Edit</button>
                <button onClick={() => remove(p.id)} className="admin-btn danger">Delete</button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Library picker modal — choose any photo from the media library */}
      {libraryFor && (
        <div className="fixed inset-0 z-[80] flex items-center justify-center p-4" data-testid="library-modal">
          <div className="absolute inset-0 bg-black/70" onClick={() => setLibraryFor(null)} />
          <div className="relative admin-card w-full max-w-5xl max-h-[85vh] flex flex-col p-6 md:p-8">
            <div className="flex items-center justify-between gap-4 mb-5">
              <h3 className="font-serif text-[22px]">
                {libraryFor === "cover" ? "Choose cover image"
                  : libraryFor === "before" ? "Add a before photograph"
                  : libraryFor === "after" ? "Add an after photograph"
                  : "Add image to project"}
              </h3>
              <div className="flex items-center gap-3">
                <select className="admin-input !w-auto text-[12px]" value={libraryCat} onChange={(e) => { setLibraryCat(e.target.value); setLibraryLimit(48); }} data-testid="library-filter">
                  <option value="ALL">All Categories</option>
                  <option value="RESIDENTIAL">Residential</option>
                  <option value="COMMERCIAL">Commercial</option>
                  <option value="RESTORATION & RENOVATIONS">Restoration & Renovations</option>
                </select>
                <button onClick={() => setLibraryFor(null)} className="admin-btn ghost" data-testid="library-close">Close</button>
              </div>
            </div>
            <div className="overflow-y-auto pr-1">
              <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-3">
                {libraryPhotos.slice(0, libraryLimit).map((p) => (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => pickFromLibrary(p.image)}
                    data-testid={`library-pick-${p.id}`}
                    className="relative aspect-square overflow-hidden group outline outline-transparent hover:outline hover:outline-[2px] hover:outline-[var(--gold-hi)] transition-all"
                  >
                    <img src={thumbUrl(p.image, 300)} alt={p.alt_text || ""} loading="lazy" className="w-full h-full object-cover"/>
                    <span className="absolute left-2 bottom-2 right-2 text-[9px] tracking-[0.2em] uppercase text-white/90 line-clamp-1 bg-black/50 px-1 py-0.5">
                      {p.category}{p.subcategory ? ` · ${p.subcategory}` : ""}
                    </span>
                  </button>
                ))}
                {libraryPhotos.length === 0 && (
                  <div className="col-span-full py-12 text-center text-[var(--muted)] text-[13px]">No photographs in this category yet.</div>
                )}
              </div>
              {libraryPhotos.length > libraryLimit && (
                <div className="py-5 text-center">
                  <button
                    type="button"
                    onClick={() => setLibraryLimit((n) => n + 48)}
                    className="admin-btn ghost"
                    data-testid="library-show-more"
                  >
                    Show more ({libraryPhotos.length - libraryLimit} remaining)
                  </button>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </section>
  );
}

function Field({ label, children, span }) {
  return (
    <label className={`block ${span ? "md:col-span-2" : ""}`}>
      <span className="overline text-[10px] text-[var(--muted)] block mb-2">{label}</span>
      {children}
    </label>
  );
}

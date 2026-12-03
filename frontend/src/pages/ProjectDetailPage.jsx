import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../lib/api";
import { thumbUrl } from "../lib/thumb";
import { motion, useScroll, useTransform } from "framer-motion";
import { Rise } from "../components/Rise";

export default function ProjectDetailPage() {
  const { id } = useParams();
  const [project, setProject] = useState(null);
  const [neighbors, setNeighbors] = useState([]);
  const [notFound, setNotFound] = useState(false);
  const { scrollY } = useScroll();
  const parY = useTransform(scrollY, [0, 800], [0, 160]);

  useEffect(() => {
    api.get(`/projects/${id}`).then((r) => setProject(r.data)).catch(() => setNotFound(true));
    api.get("/projects").then((r) => setNeighbors(r.data));
  }, [id]);

  const related = useMemo(() => {
    if (!project) return [];
    return neighbors.filter((n) => n.id !== project.id && n.category === project.category).slice(0, 3);
  }, [neighbors, project]);

  if (notFound) {
    return (
      <main className="pt-32 pb-32 min-h-[70vh] flex items-center justify-center">
        <div className="text-center">
          <div className="overline mb-4">404</div>
          <h1 className="font-serif text-4xl mb-6">Project not found</h1>
          <Link to="/works" className="btn-pill">Back to Portfolio</Link>
        </div>
      </main>
    );
  }

  if (!project) {
    return <main className="pt-40 min-h-[70vh]"><div className="max-w-[1200px] mx-auto px-6 animate-pulse"><div className="h-8 w-32 bg-[var(--bg-1)] mb-6" /><div className="aspect-[16/9] bg-[var(--bg-1)]" /></div></main>;
  }

  return (
    <main data-testid="project-detail" className="bg-[var(--bg-0)]">
      {/* Hero */}
      <section className="relative h-[80vh] min-h-[560px] overflow-hidden">
        <motion.div style={{ y: parY }} className="absolute inset-0 will-change-transform">
          <img src={project.cover_image} alt={project.title} className="w-full h-full object-cover" />
        </motion.div>
        <div className="absolute inset-0 bg-gradient-to-t from-[var(--bg-0)] via-[var(--bg-0)]/40 to-transparent" />
        <div className="absolute inset-0 flex items-end pb-16 md:pb-20">
          <div className="max-w-[1440px] mx-auto w-full px-6 md:px-14">
            <div className="overline text-[var(--gold)] mb-6">
              {project.category === "interiors" ? "Interiors" : "Restoration & Renovation"} · {project.subcategory}
            </div>
            <h1 className="font-serif text-[clamp(2.6rem,7vw,6rem)] leading-[0.92] tracking-[-0.02em] max-w-4xl">
              {project.title}
            </h1>
            <div className="mt-6 flex flex-wrap gap-8 text-[13px] text-[var(--ink)]/80">
              {project.location && (<div><div className="overline text-[10px] text-[var(--muted)]">Location</div><div className="mt-1">{project.location}</div></div>)}
              {project.year && (<div><div className="overline text-[10px] text-[var(--muted)]">Year</div><div className="mt-1">{project.year}</div></div>)}
              <div><div className="overline text-[10px] text-[var(--muted)]">Discipline</div><div className="mt-1">{project.subcategory}</div></div>
            </div>
          </div>
        </div>
      </section>

      {/* Story */}
      {project.story && (
        <section className="py-24 md:py-32">
          <div className="max-w-[1200px] mx-auto px-6 md:px-14 grid grid-cols-1 md:grid-cols-12 gap-10">
            <Rise className="md:col-span-3">
              <div className="overline">Studio Notes</div>
            </Rise>
            <Rise className="md:col-span-8 md:col-start-5">
              <p className="font-serif text-[clamp(1.4rem,2.4vw,2rem)] italic leading-[1.35] text-[var(--ink)]/90">
                {project.story}
              </p>
            </Rise>
          </div>
        </section>
      )}

      {/* Transformation — the before / after story */}
      {(project.before_images?.length > 0 || project.after_images?.length > 0) && (
        <section data-testid="transformation" className="border-t border-[var(--line)] pb-24 md:pb-32">
          <div className="max-w-[1200px] mx-auto px-6 md:px-14 pt-20 md:pt-28">
            <Rise>
              <div className="flex items-center gap-3 mb-6">
                <span className="w-10 h-[1px] bg-[var(--gold)]" />
                <span className="overline">The Transformation</span>
              </div>
              <h2 className="font-serif text-[clamp(2rem,4.6vw,3.8rem)] leading-[1.02] tracking-[-0.01em] max-w-3xl">
                From what it was, <span className="italic text-[var(--gold)]">to what it could be.</span>
              </h2>
            </Rise>

            <Rise delay={80}>
              <div className="mt-10 max-w-2xl space-y-5 text-[15px] md:text-[16px] leading-[1.85] text-[var(--ink)]/75">
                <p>
                  Every restoration begins with listening. Before a single wall was opened, the
                  house was walked, measured and photographed — its lean, its light, the way a
                  century of weather had settled into its bones. Nothing was demolished in haste;
                  everything was first understood.
                </p>
                <p>
                  What we found was honest structure under a tired skin — brick worth keeping,
                  beams worth saving, and rooms that only needed their proportions returned to
                  them. The work that followed was equal parts archive and craft: documenting,
                  numbering, dismantling, and rebuilding with the patience the building had earned.
                </p>
                <p>
                  This is the part of a project few ever see — the dust, the tape measures, the
                  shuttered afternoons. We show it because it is where trust is built: the distance
                  between the first photograph and the last is exactly the distance between a
                  promise made and a home delivered.
                </p>
              </div>
            </Rise>

            {/* Chapter I — Before */}
            {project.before_images?.length > 0 && (
              <div className="mt-16 md:mt-20" data-testid="transformation-before">
                <Rise><div className="overline text-[var(--muted)] mb-8">Chapter I — The Space We Found</div></Rise>
                <div className="grid grid-cols-2 md:grid-cols-6 gap-4 md:gap-5">
                  {project.before_images.map((img, i) => (
                    <Rise
                      key={i}
                      delay={i * 60}
                      className={i < 2 ? "md:col-span-3" : "md:col-span-2"}
                    >
                      <figure className="group" data-testid={`before-photo-${i + 1}`}>
                        <div className="overflow-hidden aspect-[4/5] bg-[var(--bg-1)]">
                          <img
                            src={thumbUrl(img, 600)}
                            alt={`${project.title} — before ${i + 1}`}
                            loading="lazy"
                            className="w-full h-full object-cover saturate-[.82] contrast-[.97] transition-all duration-700 group-hover:saturate-100 group-hover:scale-[1.03]"
                          />
                        </div>
                        <figcaption className="mt-3 flex items-baseline gap-3">
                          <span className="font-mono-alt text-[10px] tracking-[0.18em] text-[var(--gold)]">
                            BEFORE · {String(i + 1).padStart(2, "0")}
                          </span>
                          <span className="hairline flex-1" />
                        </figcaption>
                      </figure>
                    </Rise>
                  ))}
                </div>
              </div>
            )}

            {/* The beat between chapters */}
            <Rise>
              <div className="my-16 md:my-24 flex items-center gap-6">
                <span className="hairline flex-1" />
                <span className="overline text-[var(--gold)] text-center">Then — months of quiet, deliberate work</span>
                <span className="hairline flex-1" />
              </div>
            </Rise>

            {/* Chapter II — After */}
            <div data-testid="transformation-after">
              <Rise><div className="overline text-[var(--muted)] mb-8">Chapter II — The Return</div></Rise>
              {project.after_images?.length > 0 ? (
                <div className="grid grid-cols-2 md:grid-cols-6 gap-4 md:gap-5">
                  {project.after_images.map((img, i) => (
                    <Rise
                      key={i}
                      delay={i * 60}
                      className={i < 2 ? "md:col-span-3" : "md:col-span-2"}
                    >
                      <figure className="group" data-testid={`after-photo-${i + 1}`}>
                        <div className="overflow-hidden aspect-[4/5] bg-[var(--bg-1)]">
                          <img
                            src={thumbUrl(img, 600)}
                            alt={`${project.title} — after ${i + 1}`}
                            loading="lazy"
                            className="w-full h-full object-cover transition-transform duration-700 group-hover:scale-[1.03]"
                          />
                        </div>
                        <figcaption className="mt-3 flex items-baseline gap-3">
                          <span className="font-mono-alt text-[10px] tracking-[0.18em] text-[var(--gold)]">
                            AFTER · {String(i + 1).padStart(2, "0")}
                          </span>
                          <span className="hairline flex-1" />
                        </figcaption>
                      </figure>
                    </Rise>
                  ))}
                </div>
              ) : (
                <Rise>
                  <div data-testid="after-coming" className="border border-dashed border-[var(--line-strong)] px-8 py-14 text-center">
                    <p className="font-serif italic text-[20px] text-[var(--ink)]/60">
                      The after photographs are being framed — this chapter completes shortly.
                    </p>
                  </div>
                </Rise>
              )}
            </div>

            {/* Chapter III — Side by Side */}
            {project.before_images?.length > 0 && project.after_images?.length > 0 && (
              <div className="mt-20 md:mt-28" data-testid="transformation-pairs">
                <Rise>
                  <div className="overline text-[var(--muted)] mb-4">Chapter III — Side by Side</div>
                  <p className="font-serif text-[clamp(1.3rem,2.2vw,1.8rem)] italic text-[var(--ink)]/80 max-w-xl mb-10 md:mb-14">
                    The same walls, the same lane — seen before we began, and after we returned the keys.
                  </p>
                </Rise>
                <div className="space-y-10 md:space-y-16">
                  {project.before_images.slice(0, project.after_images.length).map((b, i) => (
                    <Rise key={i} delay={i * 40}>
                      <div className="relative grid grid-cols-1 md:grid-cols-2 gap-4 md:gap-6" data-testid={`pair-${i + 1}`}>
                        <figure className="relative overflow-hidden aspect-[4/3] bg-[var(--bg-1)] group">
                          <img
                            src={thumbUrl(b, 800)}
                            alt={`${project.title} — before, view ${i + 1}`}
                            loading="lazy"
                            className="w-full h-full object-cover saturate-[.82] contrast-[.97] transition-all duration-700 group-hover:saturate-100"
                          />
                          <span className="absolute top-4 left-4 overline text-[9px] bg-[var(--bg-0)]/85 backdrop-blur px-3 py-1.5 tracking-[0.22em]">
                            Before
                          </span>
                        </figure>
                        {/* gold seam with arrow */}
                        <div className="hidden md:flex absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 z-10 w-11 h-11 rounded-full bg-[var(--gold)] text-[var(--bg-0)] items-center justify-center shadow-lg">
                          <span className="text-[16px] leading-none">→</span>
                        </div>
                        <figure className="relative overflow-hidden aspect-[4/3] bg-[var(--bg-1)] group">
                          <img
                            src={thumbUrl(project.after_images[i], 800)}
                            alt={`${project.title} — after, view ${i + 1}`}
                            loading="lazy"
                            className="w-full h-full object-cover transition-transform duration-700 group-hover:scale-[1.03]"
                          />
                          <span className="absolute top-4 right-4 overline text-[9px] bg-[var(--gold)] text-[var(--bg-0)] px-3 py-1.5 tracking-[0.22em]">
                            After
                          </span>
                        </figure>
                      </div>
                    </Rise>
                  ))}
                </div>
              </div>
            )}
          </div>
        </section>
      )}

      {/* Gallery */}
      {project.images?.length > 0 && (
        <section className="pb-24 md:pb-32">
          <div className="max-w-[1440px] mx-auto px-6 md:px-14 grid grid-cols-1 md:grid-cols-12 gap-6">
            {project.images.map((img, i) => (
              <Rise key={i} className={i % 3 === 0 ? "md:col-span-8" : "md:col-span-4"}>
                <div className="overflow-hidden">
                  <img src={img} alt="" className="w-full h-full object-cover" loading="lazy" />
                </div>
              </Rise>
            ))}
          </div>
        </section>
      )}

      {/* Related */}
      {related.length > 0 && (
        <section className="pb-24 md:pb-32 border-t border-[var(--line)] pt-20">
          <div className="max-w-[1440px] mx-auto px-6 md:px-14">
            <div className="flex items-end justify-between mb-10">
              <h2 className="font-serif text-[clamp(2rem,4vw,3.5rem)] tracking-tight">Related Projects</h2>
              <Link to="/works" className="btn-pill">All Works</Link>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6 md:gap-8">
              {related.map((p) => (
                <Link key={p.id} to={`/works/${p.id}`} className="proj-card block group">
                  <div className="aspect-[4/5]">
                    <img src={p.cover_image} alt={p.title} className="w-full h-full object-cover" />
                  </div>
                  <div className="absolute inset-x-0 bottom-0 p-5 z-10">
                    <div className="overline text-[10px] text-[var(--gold)] mb-1">{p.subcategory}</div>
                    <div className="font-serif text-[22px]">{p.title}</div>
                  </div>
                </Link>
              ))}
            </div>
          </div>
        </section>
      )}
    </main>
  );
}

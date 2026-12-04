import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../lib/api";
import { thumbUrl } from "../lib/thumb";
import { motion, useScroll, useTransform } from "framer-motion";
import { Rise } from "../components/Rise";


/** Inline magazine figure — floats into the article column on desktop. */
function Fig({ src, kind, cap, side, title, idx }) {
  const floatCls = side === "left" ? "md:float-left md:mr-10" : "md:float-right md:ml-10";
  return (
    <figure
      className={`mb-8 md:mb-10 w-full md:w-[46%] ${floatCls}`}
      data-testid={`story-fig-${kind.toLowerCase()}-${idx}`}
    >
      <div className="overflow-hidden aspect-[4/3] bg-[var(--bg-1)] group">
        <img
          src={thumbUrl(src, 800)}
          alt={`${title} — ${kind.toLowerCase()}, ${cap}`}
          loading="lazy"
          className={`w-full h-full object-cover transition-all duration-700 group-hover:scale-[1.02] ${
            kind === "BEFORE" ? "saturate-[.82] contrast-[.97] group-hover:saturate-100" : ""
          }`}
        />
      </div>
      <figcaption className="mt-3 flex items-baseline gap-3">
        <span className={`font-mono-alt text-[10px] tracking-[0.18em] ${kind === "AFTER" ? "text-[var(--gold)]" : "text-[var(--muted)]"}`}>
          {kind}{cap ? ` — ${cap.toUpperCase()}` : ""}
        </span>
        <span className="hairline flex-1" />
      </figcaption>
    </figure>
  );
}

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

  const B = project.before_images || [];
  const A = project.after_images || [];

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

      {/* The Transformation — a magazine feature */}
      {(project.before_images?.length > 0 || project.after_images?.length > 0 || (project.story_blocks || []).length > 0) && (
        <section data-testid="transformation" className="border-t border-[var(--line)] pb-24 md:pb-32">
          <div className="max-w-[1200px] mx-auto px-6 md:px-14 pt-20 md:pt-28">
            <Rise>
              <div className="flex items-center gap-3 mb-6">
                <span className="w-10 h-[1px] bg-[var(--gold)]" />
                <span className="overline">The Transformation · A Restoration Journal</span>
              </div>
              <h2 className="font-serif text-[clamp(2rem,4.6vw,3.8rem)] leading-[1.02] tracking-[-0.01em] max-w-3xl">
                From what it was, <span className="italic text-[var(--gold)]">to what it could be.</span>
              </h2>
            </Rise>

            {/* ── the feature article: CMS story blocks, or the built-in layout ── */}
            {(project.story_blocks || []).length > 0 ? (
            <article data-testid="story-article" className="mt-14 md:mt-20 max-w-[880px] mx-auto text-[15px] md:text-[16.5px] leading-[1.9] text-[var(--ink)]/80">
              {(project.story_blocks || []).map((blk, i) => {
                if (blk.type === "paragraph") return (
                  <Rise key={i}><p data-testid={`story-para-${i}`} className={`${i > 0 ? "mt-8 " : ""}${blk.drop_cap ? "first-letter:font-serif first-letter:text-[3.4em] first-letter:leading-[0.8] first-letter:float-left first-letter:mr-3 first-letter:mt-1 first-letter:text-[var(--gold)]" : ""}`}>{blk.text}</p></Rise>
                );
                if (blk.type === "image") return (
                  <Rise key={i}><Fig src={blk.image} kind={blk.kind || "AFTER"} cap={blk.caption || ""} side={blk.side || "right"} title={project.title} idx={i + 1} /></Rise>
                );
                if (blk.type === "pullquote") return (
                  <Rise key={i}><blockquote className="clear-both my-14 md:my-20 text-center" data-testid="story-pullquote">
                    <div className="hairline w-16 mx-auto mb-8" />
                    <p className="font-serif italic text-[clamp(1.5rem,3vw,2.3rem)] leading-[1.25] text-[var(--ink)]">&ldquo;{blk.text}&rdquo;</p>
                    <div className="hairline w-16 mx-auto mt-8" />
                  </blockquote></Rise>
                );
                if (blk.type === "feature") return (
                  <Rise key={i}><figure className="clear-both my-14 md:my-20 lg:-mx-[18%]" data-testid="story-feature">
                    <div className="overflow-hidden aspect-[16/10] md:aspect-[21/9] bg-[var(--bg-1)]">
                      <img src={thumbUrl(blk.image, 1200)} alt={blk.caption || project.title} loading="lazy" className="w-full h-full object-cover" />
                    </div>
                    {blk.caption && <figcaption className="mt-4 flex items-baseline gap-3"><span className="font-mono-alt text-[10px] tracking-[0.18em] text-[var(--gold)]">{blk.caption}</span><span className="hairline flex-1" /></figcaption>}
                  </figure></Rise>
                );
                if (blk.type === "pair") return (
                  <Rise key={i}><div className="grid grid-cols-2 gap-4 md:gap-6 my-12 clear-both" data-testid={`story-pair-${i}`}>
                    {[[blk.image, blk.caption], [blk.image2, blk.caption2]].filter(([s]) => s).map(([s, c], j) => (
                      <figure key={j} className="group">
                        <div className="overflow-hidden aspect-[4/5] bg-[var(--bg-1)]">
                          <img src={thumbUrl(s, 600)} alt={c || project.title} loading="lazy" className={`w-full h-full object-cover transition-transform duration-700 group-hover:scale-[1.03] ${blk.kind === "BEFORE" ? "saturate-[.82]" : ""}`} />
                        </div>
                        {c && <figcaption className="mt-3 flex items-baseline gap-3"><span className={`font-mono-alt text-[10px] tracking-[0.18em] ${blk.kind === "BEFORE" ? "text-[var(--muted)]" : "text-[var(--gold)]"}`}>{c}</span><span className="hairline flex-1" /></figcaption>}
                      </figure>
                    ))}
                  </div></Rise>
                );
                return null;
              })}
              <div className="clear-both" />
              <div className="mt-12 flex items-center gap-4">
                <span className="hairline flex-1" />
                <span className="overline text-[var(--muted)]">Restoration & photography — Caremanto Solutions</span>
                <span className="hairline flex-1" />
              </div>
            </article>
            ) : (
            <>
            <article data-testid="story-article" className="mt-14 md:mt-20 max-w-[880px] mx-auto text-[15px] md:text-[16.5px] leading-[1.9] text-[var(--ink)]/80">
              <Rise>
                {B[0] && <Fig src={B[0]} kind="BEFORE" cap="as we found it" side="right" title={project.title} idx={1} />}
                <p className="first-letter:font-serif first-letter:text-[3.4em] first-letter:leading-[0.8] first-letter:float-left first-letter:mr-3 first-letter:mt-1 first-letter:text-[var(--gold)]">
                  On a lane that has watched a century of mornings, the corner shop had gone quiet
                  long before we arrived. Its shutters came down one evening years ago and never
                  quite went back up; inside, a stillness had settled over everything — the kind
                  only time applies. Where others saw a tired shell, we saw a room waiting for its
                  next life. Every restoration we accept begins exactly here: standing in the
                  dust, listening.
                </p>
              </Rise>
              <Rise>
                {B[1] && <Fig src={B[1]} kind="BEFORE" cap="the survey" side="left" title={project.title} idx={2} />}
                <p className="mt-8">
                  Before a single tile was lifted, the building was read cover to cover. Every wall
                  measured, every sag in the beamwork noted, every layer of paint counted like
                  rings on a tree. This archive — unglamorous, patient — is the foundation under
                  everything that follows. It is also our promise in practice: we commit in
                  writing only to what we have first understood.
                </p>
              </Rise>
              <Rise>
                {B[2] && <Fig src={B[2]} kind="BEFORE" cap="the bones" side="right" title={project.title} idx={3} />}
                <p className="mt-8">
                  Then came the unmaking. The long room was stripped to brick and beam, false
                  ceilings lowered gently, eighty years of additions peeled back in the order they
                  were added. There is a discipline to demolition done well — remove only what
                  time has broken, keep everything it has made beautiful. The bones, when we
                  reached them, were honest and strong.
                </p>
              </Rise>
              <Rise>
                {B[3] && <Fig src={B[3]} kind="BEFORE" cap="the back room" side="left" title={project.title} idx={4} />}
                <p className="mt-8">
                  Some corners we photographed simply to remember — the blue back room with its
                  counter worn smooth by generations of elbows, wiring older than most of our
                  crew. Not everything in an old building needs replacing. Some of it needs
                  thanking first.
                </p>
                <div className="clear-both" />
              </Rise>

              {/* pull quote */}
              <Rise>
                <blockquote className="clear-both my-14 md:my-20 text-center" data-testid="story-pullquote">
                  <div className="hairline w-16 mx-auto mb-8" />
                  <p className="font-serif italic text-[clamp(1.5rem,3vw,2.3rem)] leading-[1.25] text-[var(--ink)]">
                    “Remove only what time has broken. <span className="text-[var(--gold)]">Keep everything it has made beautiful.”</span>
                  </p>
                  <div className="hairline w-16 mx-auto mt-8" />
                </blockquote>
              </Rise>

              <Rise>
                {B[4] && <Fig src={B[4]} kind="BEFORE" cap="mid-works" side="left" title={project.title} idx={5} />}
                <p>
                  Through the working months the shop looked like a held breath — debris sorted,
                  services rerun, the old counter's footprint marked out for what would take its
                  place. It is the chapter few clients photograph and fewer studios show. We
                  insist on it. Trust is not built in the reveal; it is built here, in the middle,
                  in the mess, on schedule.
                </p>
                <div className="clear-both" />
              </Rise>
            </article>

            {/* full-width reveal */}
            {A[0] && (
              <Rise>
                <figure className="my-14 md:my-20" data-testid="story-feature">
                  <div className="overflow-hidden aspect-[16/10] md:aspect-[21/9] bg-[var(--bg-1)]">
                    <img
                      src={thumbUrl(A[0], 1200)}
                      alt={`${project.title} — the finished façade at night`}
                      loading="lazy"
                      className="w-full h-full object-cover"
                    />
                  </div>
                  <figcaption className="mt-4 flex items-baseline gap-3 max-w-[880px] mx-auto">
                    <span className="font-mono-alt text-[10px] tracking-[0.18em] text-[var(--gold)]">AFTER — THE SAME LANE, ANOTHER CENTURY</span>
                    <span className="hairline flex-1" />
                  </figcaption>
                </figure>
              </Rise>
            )}

            <article className="max-w-[880px] mx-auto text-[15px] md:text-[16.5px] leading-[1.9] text-[var(--ink)]/80">
              <Rise>
                {A[1] && <Fig src={A[1]} kind="AFTER" cap="the doors, open again" side="right" title={project.title} idx={1} />}
                <p>
                  And then, one evening, the lane got its corner back. The façade returned in mint
                  and cane, the mural blooming where shutters once hung, light spilling outward
                  instead of gathering dust. The shop that had gone quiet now opens its doors as{" "}
                  <em>{project.title}</em> — a café of marble counters, rattan pendants and slow
                  mornings.
                </p>
              </Rise>
              <Rise>
                {A[2] && <Fig src={A[2]} kind="AFTER" cap="the long room" side="left" title={project.title} idx={2} />}
                <p className="mt-8">
                  Inside, the room was composed as a single enfilade — seating drawn along one
                  wall, the espresso bar anchoring the far end. Stone underfoot, warm timber
                  overhead, and light layered low and golden so the room glows at the hour the
                  lane comes out to walk. Every material was chosen to age gracefully: marble
                  that takes a patina, cane that deepens, mint that sits easy against old brick.
                </p>
              </Rise>
              <Rise>
                {A[3] && <Fig src={A[3]} kind="AFTER" cap="the bar" side="right" title={project.title} idx={3} />}
                <p className="mt-8">
                  The bar is the heart of it — the machine's hum, cups lined like a small
                  orchestra, the day's first regulars greeted by name. A century ago this counter
                  measured out provisions; today it pours something slower.
                </p>
                <div className="clear-both" />
              </Rise>

              {/* detail run — two-up weave */}
              <Rise>
                <div className="grid grid-cols-2 gap-4 md:gap-6 my-12 clear-both" data-testid="story-details">
                  {[
                    { src: A[5], cap: "the counter" },
                    { src: A[4], cap: "the evening wall" },
                    { src: A[6], cap: "the wash corner" },
                    { src: A[7], cap: "set for two" },
                  ].filter((d) => d.src).map((d, i) => (
                    <figure key={i} className="group">
                      <div className="overflow-hidden aspect-[4/5] bg-[var(--bg-1)]">
                        <img
                          src={thumbUrl(d.src, 600)}
                          alt={`${project.title} — ${d.cap}`}
                          loading="lazy"
                          className="w-full h-full object-cover transition-transform duration-700 group-hover:scale-[1.03]"
                        />
                      </div>
                      <figcaption className="mt-3 flex items-baseline gap-3">
                        <span className="font-mono-alt text-[10px] tracking-[0.18em] text-[var(--gold)]">AFTER — {d.cap.toUpperCase()}</span>
                        <span className="hairline flex-1" />
                      </figcaption>
                    </figure>
                  ))}
                </div>
              </Rise>

              <Rise>
                <p>
                  It is in the small things that a transformation completes itself: the counter
                  where regulars now lean, a wash corner resolved in white marble, a wall of quiet
                  words, tables set for two at a time. This room once sold provisions; today it
                  serves conversation. That, in the end, is the whole craft — not making old
                  places new, but making them continue.
                </p>
                <div className="mt-12 flex items-center gap-4">
                  <span className="hairline flex-1" />
                  <span className="overline text-[var(--muted)]">Restoration & photography — Caremanto Solutions</span>
                  <span className="hairline flex-1" />
                </div>
              </Rise>
            </article>
            </>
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

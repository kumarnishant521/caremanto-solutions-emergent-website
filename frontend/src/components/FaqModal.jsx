import { useEffect, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Plus, X } from "lucide-react";

/**
 * FaqModal — full-screen editorial FAQ overlay opened from the footer.
 * Thirty honest answers to the questions clients actually ask us.
 */

const QA_GROUPS = [
  {
    label: "Getting Started",
    items: [
      {
        q: "What services does Caremanto Solutions offer?",
        a: "Full-service interior design and restoration & renovation — for homes and commercial spaces. We take a project from the first sketch to the final handover, including design, materials, execution and styling.",
      },
      {
        q: "Which areas do you serve?",
        a: "We are based in Mumbai and take on projects across the city and its suburbs. Select projects across India are considered after an initial consultation.",
      },
      {
        q: "How do I begin a project with you?",
        a: "Start with a free consultation — in person or over a call. We understand your space, style and budget, then follow with a site study and a written proposal.",
      },
      {
        q: "Do you take on small projects, like a single room?",
        a: "Yes. From a single-room refresh to an entire residence or office — every project receives the same design rigour.",
      },
      {
        q: "Can I hire you only for design, without execution?",
        a: "Absolutely. Our design-only package includes concepts, detailed drawings, 3D views and a complete material schedule you can execute with your own contractor.",
      },
    ],
  },
  {
    label: "Budget & Transparency",
    items: [
      {
        q: "How much does interior design cost?",
        a: "It depends on the area, scope and level of finish. After the consultation you receive a transparent, itemised estimate — so you always know exactly what you are paying for.",
      },
      {
        q: "How is your pricing structured?",
        a: "Design fee plus an open, itemised bill of quantities for materials and labour. No lump-sum black boxes, no hidden charges — ever.",
      },
      {
        q: "Can you work within my budget?",
        a: "Yes. Tell us your number and we design to it — showing you honestly where to spend, where to save, and what each choice trades off.",
      },
      {
        q: "What affects the cost the most?",
        a: "Materials, custom joinery, the extent of civil work, and the level of finish. We walk you through each cost driver before you commit.",
      },
      {
        q: "If prices change mid-project, who bears the difference?",
        a: "Once a scope and estimate are signed, the agreed rates hold. Any change you request is quoted and approved in writing before it is executed.",
      },
    ],
  },
  {
    label: "Timelines & Commitments",
    items: [
      {
        q: "How long does a typical project take?",
        a: "A single room takes about 4–6 weeks and a 2BHK around 10–12 weeks. Larger homes and commercial spaces are scheduled individually — and every timeline is committed in writing.",
      },
      {
        q: "How do you ensure the project finishes on time?",
        a: "A milestone schedule is agreed before work begins, procurement is planned in advance, and a dedicated project manager tracks the site daily against that schedule.",
      },
      {
        q: "What happens if there is a delay?",
        a: "We tell you first — with the reason and a revised date — before you ever have to ask. Timely delivery is a commitment we treat as seriously as the design itself.",
      },
      {
        q: "How soon can work start after I sign up?",
        a: "Typically within one to two weeks of design sign-off, once materials are ordered and the site plan is frozen.",
      },
      {
        q: "Will I be disturbed while work is ongoing?",
        a: "We phase noisy and dusty work, protect finished areas, and keep working hours within society norms — disruption is planned down, never ignored.",
      },
    ],
  },
  {
    label: "Materials & Quality",
    items: [
      {
        q: "Do you supply materials, or can I buy my own?",
        a: "Both. We can source trade-quality materials at transparent rates, or happily work with materials you purchase — the choice is always yours.",
      },
      {
        q: "What quality of materials do you use?",
        a: "Only reputed, branded, ISI-marked materials. Every brand and specification is listed in your estimate, so what is promised is what arrives on site.",
      },
      {
        q: "Is there a warranty on the work?",
        a: "Yes — a workmanship warranty on our execution, and all manufacturer warranties on materials and appliances are passed on to you with documentation.",
      },
      {
        q: "How do you control quality during execution?",
        a: "Stage-wise quality checks, designer site visits at every milestone, and a client walkthrough before each stage is closed and billed.",
      },
      {
        q: "Can I see samples before deciding?",
        a: "Of course. Material boards, finish samples and hardware options are presented for your approval before anything is ordered.",
      },
    ],
  },
  {
    label: "Restoration & Renovation",
    items: [
      {
        q: "Do you work on old buildings and heritage spaces?",
        a: "Yes — restoration is one of our two core practices. We document, study and preserve the original character of a building before we intervene.",
      },
      {
        q: "Can you renovate only a kitchen or bathroom?",
        a: "Yes. Modular kitchens and bathroom renovations are among our most common focused scopes.",
      },
      {
        q: "Will renovation damage the existing structure?",
        a: "No. We assess and protect the structure first, and document existing conditions before any work begins — integrity of the building comes before aesthetics.",
      },
      {
        q: "Can my old furniture be restored and reused?",
        a: "We love doing exactly that. Heirloom and solid-wood pieces are assessed, restored and thoughtfully reintegrated into the new design.",
      },
      {
        q: "Do I need to move out during a renovation?",
        a: "Not always. For partial renovations we plan phased execution so you can continue living at home; for full renovations we recommend it and tell you so upfront.",
      },
    ],
  },
  {
    label: "Payments & Handover",
    items: [
      {
        q: "How are payments scheduled?",
        a: "Milestone-based: a booking advance to begin design, then stage payments tied to completed, approved work. Every payment is documented and receipted.",
      },
      {
        q: "Do you handle society permissions and NOCs?",
        a: "Yes — we assist with society NOCs and the documentation societies typically require before renovation work begins.",
      },
      {
        q: "Who handles plumbing and electrical work?",
        a: "Licensed in-house and partner teams handle all plumbing, electrical and HVAC work, coordinated under the same project manager as everything else.",
      },
      {
        q: "What happens at handover?",
        a: "A final joint walkthrough, resolution of any snag-list items, a care and maintenance guide for your finishes, and all warranty documents handed over.",
      },
      {
        q: "What if something needs fixing after handover?",
        a: "Call us. Snag resolution and after-sales support continue through the warranty period — our commitment does not end at handover.",
      },
    ],
  },
];

export default function FaqModal({ open, onClose }) {
  const [openIdx, setOpenIdx] = useState(null);

  // Esc closes; lock body scroll while open.
  useEffect(() => {
    if (!open) return;
    setOpenIdx(null);
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = prev;
    };
  }, [open, onClose]);

  let n = 0;

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          data-testid="faq-modal"
          className="fixed inset-0 z-[95] flex items-stretch md:items-center justify-center"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.25 }}
        >
          <div
            className="absolute inset-0 bg-black/70 backdrop-blur-md"
            onClick={onClose}
            data-testid="faq-backdrop"
          />
          <motion.div
            className="relative w-full md:max-w-3xl md:my-10 md:mx-6 h-full md:h-auto md:max-h-[calc(100vh-5rem)] bg-[var(--bg-0)] border border-[var(--line)] flex flex-col overflow-hidden"
            initial={{ opacity: 0, y: 32 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 24 }}
            transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }}
          >
            {/* header */}
            <div className="shrink-0 px-6 md:px-12 pt-10 md:pt-12 pb-6 border-b border-[var(--line)]">
              <div className="flex items-start justify-between gap-6">
                <div>
                  <div className="flex items-center gap-3 mb-4">
                    <span className="w-10 h-[1px] bg-[var(--gold)]" />
                    <span className="overline">Frequently Asked</span>
                  </div>
                  <h2 className="font-serif text-[clamp(1.8rem,4vw,2.8rem)] leading-[1.05] tracking-[-0.01em]">
                    Thirty questions, <span className="italic text-[var(--gold)]">honestly answered.</span>
                  </h2>
                </div>
                <button
                  type="button"
                  onClick={onClose}
                  aria-label="Close FAQ"
                  data-testid="faq-close"
                  className="mt-1 inline-flex items-center justify-center w-10 h-10 border border-[var(--line-strong)] text-[var(--ink)]/70 hover:text-[var(--gold)] hover:border-[var(--gold)] transition-colors"
                >
                  <X size={18} strokeWidth={1.6} />
                </button>
              </div>
            </div>

            {/* scrollable Q&A list */}
            <div className="flex-1 overflow-y-auto px-6 md:px-12 py-8" data-testid="faq-list">
              {QA_GROUPS.map((group) => (
                <div key={group.label} className="mb-10 last:mb-4">
                  <div className="overline text-[var(--gold)] mb-4">{group.label}</div>
                  <div className="divide-y divide-[var(--line)] border-t border-b border-[var(--line)]">
                    {group.items.map((item) => {
                      n += 1;
                      const idx = n;
                      const isOpen = openIdx === idx;
                      return (
                        <div key={idx} data-testid={`faq-item-${String(idx).padStart(2, "0")}`}>
                          <button
                            type="button"
                            onClick={() => setOpenIdx(isOpen ? null : idx)}
                            aria-expanded={isOpen}
                            data-testid={`faq-question-${String(idx).padStart(2, "0")}`}
                            className="w-full flex items-center justify-between gap-6 py-4 text-left group"
                          >
                            <span className="flex items-baseline gap-4">
                              <span className="font-mono-alt text-[10px] text-[var(--muted)]">
                                {String(idx).padStart(2, "0")}
                              </span>
                              <span className={`text-[15px] md:text-[16px] transition-colors ${isOpen ? "text-[var(--gold)]" : "group-hover:text-[var(--gold)]"}`}>
                                {item.q}
                              </span>
                            </span>
                            <Plus
                              size={16}
                              strokeWidth={1.6}
                              className={`shrink-0 text-[var(--muted)] transition-transform duration-300 ${isOpen ? "rotate-45 text-[var(--gold)]" : ""}`}
                            />
                          </button>
                          <AnimatePresence initial={false}>
                            {isOpen && (
                              <motion.div
                                initial={{ height: 0, opacity: 0 }}
                                animate={{ height: "auto", opacity: 1 }}
                                exit={{ height: 0, opacity: 0 }}
                                transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1] }}
                                className="overflow-hidden"
                              >
                                <p
                                  className="pb-5 pl-9 md:pl-10 pr-4 text-[14px] leading-relaxed text-[var(--ink)]/75 max-w-2xl"
                                  data-testid={`faq-answer-${String(idx).padStart(2, "0")}`}
                                >
                                  {item.a}
                                </p>
                              </motion.div>
                            )}
                          </AnimatePresence>
                        </div>
                      );
                    })}
                  </div>
                </div>
              ))}

              <p className="text-[13px] text-[var(--muted)] mt-8 pb-2">
                Something else on your mind? Call us on +91 95959 44417 or request a free
                consultation — we answer everything ourselves.
              </p>
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

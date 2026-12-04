import { useEffect, useState } from "react";
import { Rise } from "./Rise";

/**
 * Brand Associations — a quiet editorial strip of the material & fixture
 * houses the studio specifies. Sits on the home page just above the
 * client testimonials. Logos are served from the site's own media
 * pipeline and rendered in ink; colour returns on hover.
 */
const BRANDS = [
  { name: "Kohler", file: "c411d03d32654ce3b49715a3f4756ce2.png" },
  { name: "Jaquar", file: "eb7297d88d3449bd8b6741406255f23b.png" },
  { name: "Roff", file: "a4989ee4dce34fee81e719573ae35119.png" },
  { name: "Pidilite", file: "5f2acdaa7cb744d7a6f57012fc854fba.png" },
  { name: "Johnson", file: "5cac21745ffb40efbccd41bf72d7d463.png" },
  { name: "Kajaria", file: "3fa7ce83ff894215b2b8b52282eb7f3e.png" },
  { name: "Asian Paints", file: "9c9d5be0924a41af981059af1a25dff4.png" },
  { name: "GM Modular", file: "4ff0d48d265e4ecbb622806715a2329d.png" },
];

const logoUrl = (file, w) => `/api/files/caremanto/uploads/${file}?w=${w}`;

export default function BrandAssociations() {
  const [loaded, setLoaded] = useState({});
  return (
    <section
      data-testid="brand-associations-section"
      className="relative bg-[var(--bg-1)] py-20 md:py-28 border-t border-[var(--line)]"
    >
      <div className="max-w-[1440px] mx-auto px-6 md:px-14">
        <Rise>
          <div className="overline mb-4 text-center">In Association With</div>
        </Rise>
        <Rise delay={80}>
          <h2 className="font-serif italic text-[clamp(1.4rem,2.8vw,2.2rem)] leading-[1.15] tracking-tight text-[var(--ink)]/90 text-center mb-4">
            Houses whose materials we trust.
          </h2>
        </Rise>
        <Rise delay={140}>
          <p className="text-center text-[13px] md:text-[14px] text-[var(--muted)] font-light max-w-xl mx-auto mb-12 md:mb-16">
            Fittings, finishes and surfaces specified from India's most
            dependable makers.
          </p>
        </Rise>

        <div className="grid grid-cols-2 md:grid-cols-4 border-t border-l border-[var(--line)]">
          {BRANDS.map((b, i) => (
            <Rise key={b.name} delay={i * 60} className="border-r border-b border-[var(--line)]">
              <figure
                data-testid={`brand-${b.name.toLowerCase().replace(/\s+/g, "-")}`}
                className="group flex items-center justify-center h-28 md:h-36 px-6 bg-[var(--bg-1)] transition-colors duration-500 hover:bg-[var(--bg-0)]"
              >
                <img
                  src={logoUrl(b.file, 400)}
                  alt={b.name}
                  onLoad={() => setLoaded((p) => ({ ...p, [b.name]: true }))}
                  className={`max-h-10 md:max-h-14 max-w-[70%] w-auto object-contain transition-all duration-700 ${
                    loaded[b.name]
                      ? "opacity-60 grayscale group-hover:grayscale-0 group-hover:opacity-100"
                      : "opacity-0"
                  }`}
                />
              </figure>
            </Rise>
          ))}
        </div>
      </div>
    </section>
  );
}

import React, { useEffect, useState } from "react";

// Emergent: Keep the existing local image imports/URLs from the current static grid
const brands = [
{ name: "Kohler", logo: "/api/files/caremanto/uploads/b57f289164d1445a991163c5a2fc4e4d.png?w=400" },
{ name: "Jaquar", logo: "/api/files/caremanto/uploads/5ec3910de5684a7685dc2f26922fe20e.png?w=400" },
{ name: "Roff", logo: "/api/files/caremanto/uploads/d307a6254b1644fd81a70ad0323f934f.png?w=400" },
{ name: "Pidilite", logo: "/api/files/caremanto/uploads/5f2acdaa7cb744d7a6f57012fc854fba.png?w=400" },
{ name: "Johnson", logo: "/api/files/caremanto/uploads/735071a43c1b4f9f9bd5a3a3c444a365.png?w=400" },
{ name: "Kajaria", logo: "/api/files/caremanto/uploads/9fa45688739c488c95d4419bedaab2ca.png?w=400" },
{ name: "Asian Paints", logo: "/api/files/caremanto/uploads/9c9d5be0924a41af981059af1a25dff4.png?w=400" },
{ name: "GM", logo: "/api/files/caremanto/uploads/4ff0d48d265e4ecbb622806715a2329d.png?w=400" },
{ name: "NITCO", logo: "/api/files/caremanto/uploads/31e03a45ad10488e8f706a86508213ee.png?w=400" },
{ name: "AGL", logo: "/api/files/caremanto/uploads/26a0e6a4d39a416e893c329e69345074.png?w=400" },
{ name: "Specta", logo: "/api/files/caremanto/uploads/047ec0cfe3424c059dc63940fcb6d51c.png?w=400" },
{ name: "Legrand", logo: "/api/files/caremanto/uploads/3920346429b84dfebcfe75cbc7beaa8e.png?w=400" },
{ name: "Polycab", logo: "/api/files/caremanto/uploads/893cb4211c2447b791a4e44ef173f5b5.png?w=400" },
{ name: "Häfele", logo: "/api/files/caremanto/uploads/84e76785e08b4057984ac2726544526d.png?w=400" },
{ name: "Astral", logo: "/api/files/caremanto/uploads/bc24a04824334bcda7da1bb0085a8428.png?w=400" },
{ name: "Elica", logo: "/api/files/caremanto/uploads/cf93375078634ef198bc4345fbe39253.png?w=400" },
{ name: "Faber", logo: "/api/files/caremanto/uploads/c96fb5c7da844ea08bd0604c91a35809.png?w=400" },
{ name: "Crompton", logo: "/api/files/caremanto/uploads/da2e58d189a24f779805234a8f5a14c6.png?w=400" },
{ name: "Stanley", logo: "/api/files/caremanto/uploads/76c99a5fa66744448c164172a63c3b1f.png?w=400" },
{ name: "Daikin", logo: "/api/files/caremanto/uploads/d6902e4119134f41a39463299bb21b39.png?w=400" },
{ name: "General", logo: "/api/files/caremanto/uploads/43ab43dfd043441f9ac53747a787b864.png?w=400" },
{ name: "Mitsubishi Electric", logo: "/api/files/caremanto/uploads/f3d0ecb8d37d477e9d531463e6c390de.png?w=400" },
{ name: "UltraTech Cement", logo: "/api/files/caremanto/uploads/5049ac9c3d494bfeadf62c96516f7bda.png?w=400" },
];

export default function BrandCarousel() {
const [currentIndex, setCurrentIndex] = useState(0);
const [isPaused, setIsPaused] = useState(false);

useEffect(() => {
if (isPaused) return;
const interval = setInterval(() => {
setCurrentIndex((prev) => (prev + 1) % brands.length);
}, 2500); // Changes logo every 2.5 seconds

return () => clearInterval(interval);
}, [isPaused]);

return (
<section className="w-full py-12 px-4" data-testid="brand-associations-section">
<div
className="max-w-4xl mx-auto rounded-2xl bg-[var(--bg-1)] border border-[var(--line)] py-10 px-6 text-center overflow-hidden shadow-sm"
onMouseEnter={() => setIsPaused(true)}
onMouseLeave={() => setIsPaused(false)}
onTouchStart={() => setIsPaused(true)}
onTouchEnd={() => setIsPaused(false)}
>
<h2 className="font-serif italic text-[clamp(1.4rem,2.8vw,2.2rem)] leading-[1.15] tracking-tight text-[var(--ink)]/90 mb-8">
Trusted by Leading Brands
</h2>

{/* Viewport — No Arrows */}
<div className="relative w-full overflow-hidden">
<div
className="flex transition-transform duration-500 ease-in-out"
style={{ transform: `translateX(-${currentIndex * 100}%)` }}
>
{brands.map((brand, index) => (
<div
key={index}
className="w-full flex-shrink-0 flex items-center justify-center h-24 md:h-28 px-6"
>
<img
src={brand.logo}
alt={brand.name}
className="max-h-16 md:max-h-20 max-w-[220px] object-contain"
/>
</div>
))}
</div>
</div>
</div>
</section>
);
}

import React, { useEffect, useState } from "react";

// Emergent: Keep the existing local image imports/URLs from the current static grid
const brands = [
{ name: "Kohler", logo: "/api/files/caremanto/uploads/c411d03d32654ce3b49715a3f4756ce2.png?w=400" },
{ name: "Jaquar", logo: "/api/files/caremanto/uploads/eb7297d88d3449bd8b6741406255f23b.png?w=400" },
{ name: "Roff", logo: "/api/files/caremanto/uploads/a4989ee4dce34fee81e719573ae35119.png?w=400" },
{ name: "Pidilite", logo: "/api/files/caremanto/uploads/5f2acdaa7cb744d7a6f57012fc854fba.png?w=400" },
{ name: "Johnson", logo: "/api/files/caremanto/uploads/5cac21745ffb40efbccd41bf72d7d463.png?w=400" },
{ name: "Kajaria", logo: "/api/files/caremanto/uploads/3fa7ce83ff894215b2b8b52282eb7f3e.png?w=400" },
{ name: "Asian Paints", logo: "/api/files/caremanto/uploads/9c9d5be0924a41af981059af1a25dff4.png?w=400" },
{ name: "GM", logo: "/api/files/caremanto/uploads/4ff0d48d265e4ecbb622806715a2329d.png?w=400" },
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
className="max-w-4xl mx-auto rounded-2xl bg-[#050b2e] py-10 px-6 text-center overflow-hidden shadow-sm"
onMouseEnter={() => setIsPaused(true)}
onMouseLeave={() => setIsPaused(false)}
onTouchStart={() => setIsPaused(true)}
onTouchEnd={() => setIsPaused(false)}
>
<h2 className="text-xl md:text-2xl font-semibold text-white mb-8">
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

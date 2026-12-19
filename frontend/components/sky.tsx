import { useEffect, useState } from "react";
export function Sky() {
  const [pause, set] = useState(false);
  useEffect(() => {
    const check = () => set(document.hidden);
    check();
    document.addEventListener("visibilitychange", check);
    return () => document.removeEventListener("visibilitychange", check);
  }, []);
  return (
    <div className="sky" aria-hidden>
      <svg
        viewBox="0 0 850 198"
        preserveAspectRatio="xMaxYMax meet"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.2"
      >
        <defs>
          <linearGradient id="wall" x2="0" y2="1">
            <stop stopColor="#456ca0" />
            <stop offset="1" stopColor="#0c1d3d" />
          </linearGradient>
          <radialGradient id="moon">
            <stop stopColor="#d8faff" stopOpacity=".45" />
            <stop offset="1" stopColor="#9ad8ff" stopOpacity="0" />
          </radialGradient>
          <g id="arch">
            <path d="M0 24V10Q0 5 6 1Q12 5 12 10V24Z" fill="#102544" />
            <path d="M-3 24V8Q0 2 6 -2Q14 2 15 8V24" />
          </g>
          <g id="tower" fill="url(#wall)">
            <path d="M-19 0H19L17 -72H-17Z M-21 -74H21L16 -80H-16Z M-15 -81V-101H15V-81Z M-19 -102H19L11 -107H-11Z M-11 -108Q-14 -119 0 -126Q14 -119 11 -108Z" />
            <path d="M0 -126V-135M-10 -81V-101M-4 -81V-101M4 -81V-101M10 -81V-101 M-16 -65H16M-16 -62H16M-12 -60V0M12 -60V0" />
            <use href="#arch" x="-6" y="-54" />
            <use href="#arch" x="-6" y="-25" />
          </g>
          <g id="dome">
            <path d="M-9 0V-11H9V0 M-11 -11H11L8 -14Q8 -21 0 -26Q-8 -21 -8 -14Z M0 -26V-31" />
          </g>
          <g id="wing" fill="url(#wall)">
            <path d="M0 0V-53H181V0Z M0 -45H181M0 -6H181" />
            {Array.from({ length: 9 }, (_, i) => (
              <g key={i}>
                <path d={"M" + i * 20 + " -53v-6l5 -5 5 5v6h10"} />
                <use href="#arch" x={i * 20 + 5} y="-34" />
              </g>
            ))}
          </g>
        </defs>
        <circle cx="636" cy="63" r="99" stroke="none" fill="url(#moon)" />
        <circle cx="636" cy="63" r="30" fill="#ddf7ff" stroke="none" />
        <path
          strokeWidth="1"
          opacity=".5"
          d="M220 117h112m-80 -6h98m270 -23h179m-122 -5h60m-2 -22h112M320 66h77m200 28h90M60 160h300"
        />
        <g opacity=".5" fill="#264c7c">
          {Array.from({ length: 39 }, (_, i) => (
            <rect
              key={i}
              x={110 + i * 20}
              y={166 - ((i * 29) % 38)}
              width={15 + (i % 8)}
              height="80"
            />
          ))}
          {[158, 222, 704, 810].map((x) => (
            <g key={x} transform={"translate(" + x + " 145)"}>
              <rect x="-12" width="24" height="40" />
              <use href="#dome" transform="scale(1.4)" />
            </g>
          ))}
        </g>
        <g transform="translate(490 197)" fill="url(#wall)">
          <use href="#wing" x="-235" />
          <use href="#wing" x="55" />
          <use href="#tower" x="-230" transform="translate(-62 0) scale(.73)" />
          <use href="#tower" x="230" transform="translate(62 0) scale(.73)" />
          <path d="M-60 0V-98H60V0Z M-65 -100H65L58 -106H-58Z M-56 -85H56 M-56 -81H56" />
          {[-38, -19, 0, 19, 38].map((x) => (
            <use key={x} href="#dome" x={x} y="-106" />
          ))}
          <path d="M0 -136V-172L28 -167L0 -160 M-34 0V-46Q-34 -62 0 -77Q34 -62 34 -46V0Z M-29 0V-42Q-29 -59 0 -72Q29 -59 29 -42V0Z" />
          <use href="#arch" transform="translate(-20 -57) scale(3.33)" />
          <use href="#tower" x="-66" transform="scale(1.11)" />
          <use href="#tower" x="66" transform="scale(1.11)" />
        </g>
      </svg>
      <div
        className="snow"
        style={{ animationPlayState: pause ? "paused" : "running" }}
      />
    </div>
  );
}

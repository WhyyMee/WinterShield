import React from "react";
const series = (n: number) => Array.from({ length: n }, (_, i) => i);
export type Item = "blanket" | "jacket";
export function Glyph({
  kind,
  size = 20,
}: {
  kind: Item | "shelter" | "origin" | "mark";
  size?: number;
}) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 28 28"
      stroke="currentColor"
      strokeWidth="1.5"
      fill="none"
      strokeLinejoin="round"
      strokeLinecap="round"
      aria-hidden
    >
      {kind === "mark" ? (
        <>
          <path
            d="M3 4L14 1 25 4V14Q24 21 14 27Q4 21 3 14Z"
            fill="currentColor"
          />
          <path
            d="M7 10l3 8 4-7 4 7 3-8M14 4v4m-2-3 4 2m-4 0 4-2"
            stroke="var(--paper)"
            strokeWidth="1.8"
          />
        </>
      ) : kind === "shelter" ? (
        <>
          <path d="M2 13L14 3l12 10M5 11v14h18V11M10 25V15h8v10" />
          <path d="M14 8v4m-2-2h4" />
        </>
      ) : kind === "origin" ? (
        <>
          <path d="M2 25h24M3 25V9L14 3l11 6v16M7 25V12h14v13M7 16h14M7 20h14" />
        </>
      ) : kind === "blanket" ? (
        <>
          <path d="M5 14h17q5 4 0 8H6q-4 0-4-4t3-4L10 6h14v11M7 18h14M10 10h14M16 6l-4 8" />
        </>
      ) : (
        <>
          <path d="M10 4h8l1 2 4 2 3 14-4 1-3-10v12H9V13L6 23l-4-1L5 8l4-2Z" />
          <path d="M9 6l5 4 5-4M14 10v15M9 15h10M9 20h10" />
        </>
      )}
    </svg>
  );
}
// Hand-built architectural etching. Repeated arches and hatch marks share their own ink plates.
export function Skyline() {
  return (
    <svg
      className="etch"
      viewBox="0 0 960 244"
      aria-hidden
      fill="none"
      stroke="currentColor"
      strokeWidth="1.05"
      strokeLinejoin="round"
      strokeLinecap="round"
    >
      <defs>
        <pattern
          id="engrave"
          width="4"
          height="6"
          patternUnits="userSpaceOnUse"
        >
          <path
            d="M1 0v6"
            strokeWidth=".8"
            stroke="currentColor"
            opacity=".6"
          />
        </pattern>
        <pattern
          id="screenprint"
          width="3"
          height="3"
          patternUnits="userSpaceOnUse"
        >
          <circle cx="1" cy="1" r=".68" fill="currentColor" stroke="none" />
        </pattern>
        <g id="cupola">
          <path
            fill="var(--paper)"
            d="M-8 0v-17h16V0M-11-17h22l-3-3H-8zM-7-20q-2-7 7-12 9 5 7 12Z"
          />
          <path d="M0-32v-7M-2-34h4M-5 0v-13q5-6 10 0V0M0 0v-17M0-30q5 4 4 10" />
        </g>
        <g id="arch">
          <path d="M0 20V7Q0 3 5 0Q10 3 10 7V20Z" fill="url(#engrave)" />
          <path d="M2 20V8Q2 5 5 3Q8 5 8 8V20" strokeWidth=".7" />
        </g>
        <g id="forttower">
          <path fill="var(--paper)" d="M-14 0v-64h28V0Z M-17-64h34l-4-4h-26Z" />
          <path d="M-14-57H14M-10-55V0M10-55V0M-14-23h28M-14-20h28M-13-61h26" />
          <path d="M4-56h9V0H4z" fill="url(#engrave)" />
          <use href="#cupola" transform="translate(0 -68) scale(1.3)" />
          <use href="#arch" x="-6" y="-49" />
        </g>
        <g id="canopy">
          <path
            d="M-20 0Q-17-29-3-30Q10-37 16-16Q23-12 20 0Z"
            fill="url(#screenprint)"
            strokeWidth=".7"
          />
          <path d="M0 0v-24M-9-23 0-10 9-20M-12-14 0-5 7-11" />
        </g>
        <g id="tomb" fill="var(--paper)">
          <path d="M-141 0v-31h282V0M-141-27h282" />
          {series(20).map((i) => (
            <use key={i} href="#arch" x={-138 + 14 * i} y="-21" />
          ))}
          <path d="M-109-31v-46h218v46M-110-73h220M-110-54h220" />
          {series(14).map((i) => (
            <g
              key={i}
              transform={"translate(" + (-104 + 15 * i) + " -70) scale(.67)"}
            >
              <use href="#arch" />
              <use href="#arch" y="29" />
            </g>
          ))}
          {[-90, -50, 50, 90].map((x) => (
            <use href="#cupola" key={x} x={x} y="-77" />
          ))}
          <path d="M-34-95v-14h68v14M-37-109q-18-31 14-47q14-6 23-16q9 10 23 16q32 16 14 47Z" />
          <path
            d="M0-171v-19m-3 9h6m-5-4h4M-31-112q-11-27 10-40m48 42q17-27-10-46M21-110q15-35-15-55M-35-105h70"
            fill="none"
          />
          <path d="M-40-31v-67h80v67M-43-99h86M-32-31v-62h64v62M-23-31v-32q0-11 23-24q23 13 23 24v32" />
          <path
            d="M-19-32v-29q0-10 19-21q19 11 19 21v29z"
            fill="url(#engrave)"
          />
        </g>
      </defs>
      <g opacity=".54">
        <circle
          cx="583"
          cy="89"
          r="55"
          stroke="none"
          fill="url(#screenprint)"
        />
        <circle cx="583" cy="89" r="55" strokeWidth=".65" />
      </g>
      {series(20).map((i) => (
        <path
          key={i}
          d={
            "M" +
            (18 + ((i * 179) % 731)) +
            " " +
            (53 + i * 6) +
            "h" +
            (28 + ((i * 53) % 183))
          }
          opacity={0.14 + (i % 3) * 0.044}
          strokeWidth=".9"
        />
      ))}
      <g opacity=".24" fill="currentColor">
        {series(64).map((i) => (
          <path
            key={i}
            d={
              "M" +
              (60 + i * 14) +
              " 182v-" +
              (12 + ((i * 19) % 37)) +
              "h" +
              (8 + (i % 8)) +
              "V182Z"
            }
            fill="url(#engrave)"
            strokeWidth=".5"
          />
        ))}
      </g>
      <g opacity=".74">
        <use href="#tomb" transform="translate(259 180) scale(.69)" />
      </g>
      <g transform="translate(455 178)" fill="var(--paper)">
        <path d="M-45 0v-11h6v-85h-6v-8h12v-12h66v12h12v8h-6v85h6V0Z" />
        <path d="M17 0v-44q-1-22-17-22t-17 22V0Z" fill="url(#engrave)" />
        <path d="M-20 0v-46a20 23 0 0 1 40 0V0M-39-76h78M-40-80h80M-41-96h82M-39-85h78M-39-13h18M21-13h18M-39-17h18M21-17h18" />
        <path
          d="M27-75v58h12v-58ZM32-95v11h7v-11ZM-33-109h66v-6h-66Z"
          fill="url(#engrave)"
        />
        <circle r="5" cy="-90" />
        <path d="M-28-88h14m28 0h14M-33-60v37M-29-60v37M-25-60v37" />
      </g>
      <g transform="translate(744 179)">
        <path d="M-175 0v-40h350V0Z" fill="var(--paper)" />
        {series(32).map((i) => (
          <g key={i} transform={"translate(" + (-174 + i * 11) + " -40)"}>
            <path d="M0 0v-5l4-4 4 4v5" fill="var(--paper)" />
            <use href="#arch" transform="translate(1 11) scale(.72)" />
          </g>
        ))}
        <path d="M-175-34h350M-175-29h350M-175-6h350" />
        <use href="#forttower" transform="translate(-172 0) scale(.65)" />
        <use href="#forttower" transform="translate(172 0) scale(.65)" />
        <path d="M-63 0v-87H63V0Z" fill="var(--paper)" />
        <path d="M-63-81H63M-63-77H63M-63-45H63" />
        {series(7).map((i) => (
          <use
            key={i}
            href="#cupola"
            transform={"translate(" + (-45 + i * 15) + " -87) scale(.78)"}
          />
        ))}
        <path d="M0-116v-41l35 6-35 7M-2-154h4" />
        <path d="M-26 0v-68h52V0M-23 0v-66h46V0" fill="var(--paper)" />
        <path d="M-18 0v-36q0-12 18-23 18 11 18 23V0Z" fill="url(#engrave)" />
        <path d="M-13 0v-33q0-11 13-20 13 9 13 20V0" />
        {[-43, 33].map((x) => (
          <g key={x}>
            <use href="#arch" x={x} y="-69" />
            <use href="#arch" x={x} y="-30" />
          </g>
        ))}
        <use href="#forttower" x="-62" />
        <use href="#forttower" x="62" />
      </g>
      {series(33).map((i) => (
        <g key={i} opacity={0.45 + (i % 3) * 0.16}>
          <use
            href="#canopy"
            transform={
              "translate(" +
              (80 + i * 27) +
              " 183) scale(" +
              (0.18 + ((i * 17) % 13) / 33) +
              ")"
            }
          />
        </g>
      ))}
      <path d="M45 184H933M125 188h799M348 191h238M525 194h249" />
      {series(100).map((i) => (
        <path
          key={i}
          strokeWidth={i % 4 === 0 ? 1.5 : 0.65}
          opacity={0.12 + (i % 4) * 0.09}
          d={
            "M" +
            (31 + ((i * 181) % 866)) +
            " " +
            (187 + ((i * 17) % 51)) +
            "h" +
            (8 + ((i * 21) % 58))
          }
        />
      ))}
      <g transform="translate(372 210)" fill="currentColor">
        <path d="M-44-9Q-5-4 44-10L36-3Q-3 0-36-3Z" />
        <path d="M-25-8l4-13H4L8-8Z" fill="url(#engrave)" />
        <circle cx="22" cy="-20" r="2.2" />
        <path d="m19-9 2-8 5 1 2 7m-3-9 14 20" strokeWidth="2" />
      </g>
      {[
        [112, 90],
        [135, 75],
        [154, 82],
        [355, 45],
        [380, 49],
        [852, 51],
        [874, 38],
      ].map(([x, y]) => (
        <path
          key={x}
          transform={"translate(" + x + " " + y + ")"}
          d="M-7-3Q-2-3 0 1Q2-4 7-4"
          strokeWidth="1.6"
        />
      ))}
    </svg>
  );
}
export function Bundle({
  item,
  count,
  warm = false,
}: {
  item: Item;
  count: number;
  warm?: boolean;
}) {
  const n = count > 0 ? Math.min(4, Math.ceil(count / 10)) : 0;
  return (
    <svg
      className={"bundle " + (warm ? "gold" : "")}
      viewBox="0 0 150 110"
      aria-hidden
      stroke="currentColor"
      strokeWidth="1.55"
      strokeLinejoin="round"
      fill="none"
    >
      {!n && (
        <path
          strokeDasharray="4 4"
          opacity=".65"
          d="M12 90l58 16 67-21-57-14Z"
        />
      )}
      {series(n).map((i) => (
        <g
          key={i}
          transform={"translate(" + (i % 2 ? 1 : -1) + " " + -i * 16 + ")"}
        >
          {item === "blanket" ? (
            <>
              <path
                d="M14 77L78 59L132 72Q141 75 139 84Q138 88 132 90L71 107L14 92Q4 85 14 77Z"
                fill="var(--fabric)"
              />
              <path
                d="M14 77L72 92L136 74Q142 82 135 88L72 107L15 92Q4 85 14 77Z"
                fill="var(--sheet)"
              />
              <path
                d="M72 92L135 74Q142 80 135 88L72 107Q64 100 72 92Z"
                fill="var(--fold)"
              />
              <path
                d="M15 81l48 12q4 5-2 6L14 87M75 98l55-16M73 102l62-18"
                strokeWidth="1.2"
              />
              <path
                d="M32 72L91 87V101L101 98V84L43 69ZM99 64L35 82V97L43 99V85L108 66Z"
                fill="var(--strap)"
              />
              <path
                d="M17 76L77 60M56 66l59 14M63 64l59 14M119 69L55 87M124 71L61 89"
                opacity=".6"
                strokeWidth=".75"
              />
            </>
          ) : (
            <g transform="translate(0 8)">
              <path
                d="M20 76L60 57L88 56L128 68L136 81L78 98L18 89Z"
                fill="var(--fold)"
              />
              <path
                d="M18 76L56 55L104 55L135 70L78 88Z"
                fill="var(--fabric)"
              />
              <path
                d="M49 61L68 47L99 50L111 59L88 67L70 66Z"
                fill="var(--sheet)"
              />
              <path d="M26 72L86 85M37 67L101 81M57 61L119 76M82 66L54 82L54 94M75 89V97M37 80V92M110 79V88" />
            </g>
          )}
        </g>
      ))}
    </svg>
  );
}

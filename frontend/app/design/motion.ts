export const durations = {
  quick: 0.12,
  step: 0.24,
  shift: 0.48,
  travel: 0.8,
  stagger: 0.04,
};
export const out = [0.2, 0.75, 0.25, 1] as const;
export const both = [0.65, 0, 0.35, 1] as const;
export const spring = {
  type: "spring",
  stiffness: 360,
  damping: 30,
  mass: 0.8,
} as const;

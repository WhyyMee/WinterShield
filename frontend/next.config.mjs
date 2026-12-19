if (!["MOCK", "LIVE"].includes(process.env.NEXT_PUBLIC_MODE || "MOCK"))
  throw Error("Choose MOCK or LIVE");
export default {
  output: "export",
  devIndicators: false,
  experimental: { cpus: 2 },
  images: { unoptimized: true },
};

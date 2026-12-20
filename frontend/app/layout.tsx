import localFont from "next/font/local";
import "./globals.css";
import "./journeys.css";
import "./motion.css";
const manrope = localFont({
  src: "./fonts/manrope.woff2",
  weight: "200 800",
  variable: "--manrope",
});
const space = localFont({
  src: "./fonts/space-mono.woff2",
  weight: "400",
  variable: "--space-mono",
});
export const metadata = {
  title: "WinterShield · Delhi relief",
  description: "Coordinate winter supplies across Delhi shelters.",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={manrope.variable + " " + space.variable}>
      <body>{children}</body>
    </html>
  );
}

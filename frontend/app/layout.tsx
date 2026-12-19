import localFont from "next/font/local";
import "./globals.css";
const display = localFont({
  src: "./fonts/space-grotesk.woff2",
  weight: "300 700",
  variable: "--display",
});
const inter = localFont({
  src: "./fonts/inter.woff2",
  weight: "100 900",
  variable: "--ui",
});
export const metadata = {
  title: "WinterShield · Delhi relief",
  description: "Coordinate winter supplies across Delhi shelters.",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={display.variable + " " + inter.variable}>
      <body>{children}</body>
    </html>
  );
}

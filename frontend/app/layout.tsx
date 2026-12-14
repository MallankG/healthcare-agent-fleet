import type { Metadata, Viewport } from "next";
import { Bricolage_Grotesque, Libre_Caslon_Text } from "next/font/google";
import { THEME_SCRIPT } from "@/lib/hooks";
import "./globals.css";

// Display and UI. The width axis is used for expressive display text on the landing page.
const bricolage = Bricolage_Grotesque({
  variable: "--font-bricolage",
  subsets: ["latin"],
  axes: ["opsz", "wdth"],
  display: "swap",
});

// Reserved for people's own words: a patient's note, a clinician's reason, a quote.
const caslon = Libre_Caslon_Text({
  variable: "--font-caslon",
  subsets: ["latin"],
  weight: ["400", "700"],
  style: ["normal", "italic"],
  display: "swap",
});

export const metadata: Metadata = {
  title: { default: "Relay", template: "%s · Relay" },
  description: "AI agents that run the busywork of a hospital and hand every hard call back to a human. Synthetic demo data only.",
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#ffffff" },
    { media: "(prefers-color-scheme: dark)", color: "#0b0d12" },
  ],
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${bricolage.variable} ${caslon.variable} h-full antialiased`} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body className="flex min-h-full flex-col bg-paper text-ink">{children}</body>
    </html>
  );
}

import type { ReactNode } from "react";
import "./globals.css";

export const metadata = { title: "Hygieia", description: "Hospital agent fleet (synthetic data)" };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <div className="banner" role="note">
          Demonstration system with synthetic data. Not for real patient information. Not an emergency service.
        </div>
        {children}
      </body>
    </html>
  );
}

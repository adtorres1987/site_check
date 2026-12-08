import "./globals.css";

import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Site Check",
  description: "Fire and flood hazard screening for sites in San Bernardino County, CA.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}

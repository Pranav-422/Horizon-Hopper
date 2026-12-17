import type { Metadata } from "next";
import "@fontsource-variable/inter/index.css";
import "leaflet/dist/leaflet.css";

import "./globals.css";

export const metadata: Metadata = {
  title: "Horizon Hopper · Tamil Nadu Travel Planner",
  description:
    "Personalized travel planning for Tamil Nadu. Itineraries, route suggestions, and curated stays across 18+ cities.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <head>
        <link
          rel="stylesheet"
          href="https://fonts.googleapis.com/css2?family=Material+Symbols+Outlined:wght,FILL@100..700,0..1&display=swap"
        />
      </head>
      <body>{children}
      </body>
    </html>
  );
}

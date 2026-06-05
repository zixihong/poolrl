import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Pool",
  description: "GamePigeon-style 8-ball pool — Next.js front-end over the Python engine",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}

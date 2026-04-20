import type { Metadata } from "next";
import { IBM_Plex_Sans } from "next/font/google";
import "./globals.css";
import { Providers } from "./providers";

const ibmPlexSans = IBM_Plex_Sans({
  subsets: ["latin"],
  weight: ["300", "400", "500", "600", "700"],
  display: "swap",
  variable: "--font-ibm-plex",
});

export const metadata: Metadata = {
  title: "Redline AI — Audit Financier",
  description:
    "Plateforme d'audit automatise de documents financiers par intelligence artificielle. Detectez les erreurs, incoherences et anomalies en quelques secondes.",
  keywords: [
    "audit",
    "financier",
    "IA",
    "intelligence artificielle",
    "PDF",
    "anomalies",
  ],
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="fr" className={ibmPlexSans.variable}>
      <body className="min-h-screen bg-[hsl(210,40%,98%)] font-sans">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}

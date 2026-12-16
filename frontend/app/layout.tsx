import type { Metadata } from "next";
import { IBM_Plex_Mono, Instrument_Serif, Inter, Manrope } from "next/font/google";
import type { ReactNode } from "react";
import "@/src/app/globals.css";
import "./styles.css";
import "./details.css";
import "./components.css";
import "./screens.css";
import "./reports.css";
import "./theme.css";
import "./marketing.css";
import "./onboarding.css";
import "./settings.css";
import "./import-mapping.css";
import { ToastProvider } from "@/src/components/ui/Toast";

const fontSans = Inter({
  subsets: ["latin"],
  variable: "--font-sans",
  display: "swap",
});

const fontDisplay = Manrope({
  subsets: ["latin"],
  variable: "--font-display",
  weight: ["400", "500", "600", "700"],
  display: "swap",
});

const fontEditorial = Instrument_Serif({
  subsets: ["latin"],
  variable: "--font-editorial",
  weight: "400",
  style: ["normal", "italic"],
  display: "swap",
});

const fontMono = IBM_Plex_Mono({
  subsets: ["latin"],
  variable: "--font-mono",
  weight: ["400", "500", "600"],
  display: "swap",
});

export const metadata: Metadata = {
  title: { default: "RupeeSutra | Reconciliation, clearly", template: "%s · RupeeSutra" },
  description: "The single financial thread across every order, settlement, remittance, and bank rupee.",
};

export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <html
      lang="en"
      className={`${fontSans.variable} ${fontDisplay.variable} ${fontEditorial.variable} ${fontMono.variable}`}
    >
      <body>
        <ToastProvider>{children}</ToastProvider>
      </body>
    </html>
  );
}

import type { Metadata } from "next";
import type { ReactNode } from "react";
import { bricolage, kalam } from "@/shared/fonts/fonts";
import "@/shared/styles/tokens.css";
import "@/shared/styles/global.css";
import { LiveRegion } from "@/shared/ui/LiveRegion/LiveRegion";

export const metadata: Metadata = {
  title: { template: "%s · LifeMode", default: "LifeMode" },
  description: "Lev livet fra du er 15 år til du fyller 20 år, én måned om gangen.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="nb" className={`${bricolage.variable} ${kalam.variable}`}>
      <body>
        {children}
        <LiveRegion />
      </body>
    </html>
  );
}

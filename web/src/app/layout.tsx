import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";
import { SiteHeader } from "@/components/SiteHeader";
import { SiteFooter } from "@/components/SiteFooter";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: {
    default: "Cvlinter — see your CV the way an ATS sees it",
    template: "%s — Cvlinter",
  },
  description:
    "Upload your CV and watch a real applicant-tracking parser read it: every extracted field, every mis-read, a transparent parse score, and code-review-style lint. No AI rewriting, no black-box numbers.",
  openGraph: {
    title: "Cvlinter — see your CV the way an ATS sees it",
    description:
      "Every extracted field, every mis-read, a transparent parse score you can trace to the line. Built for software engineers.",
    siteName: "Cvlinter",
    type: "website",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body
        className={`${geistSans.variable} ${geistMono.variable} flex min-h-screen flex-col antialiased`}
      >
        <SiteHeader />
        {children}
        <SiteFooter />
      </body>
    </html>
  );
}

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
  metadataBase: new URL("https://cvlinter.com"),
  title: {
    default: "Cvlinter: see your CV the way hiring software sees it",
    template: "%s · Cvlinter",
  },
  description:
    "See what hiring software reads from your CV, what it gets wrong, and why. A score you can check line by line. No AI rewriting.",
  openGraph: {
    title: "Cvlinter: see your CV the way hiring software sees it",
    description:
      "What hiring software reads from your CV, what it gets wrong, and why. Built for software engineers.",
    siteName: "Cvlinter",
    type: "website",
  },
  twitter: {
    card: "summary_large_image",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        {/* Apply a persisted theme choice before first paint, no flash of
            the wrong theme. Absent a choice, light applies. */}
        <script
          dangerouslySetInnerHTML={{
            __html: `try{var t=localStorage.getItem("cvlinter-theme");if(t==="light"||t==="dark")document.documentElement.dataset.theme=t}catch(e){}`,
          }}
        />
      </head>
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

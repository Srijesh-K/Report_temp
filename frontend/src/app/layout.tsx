import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "ReportForge AI — Template-Aware AI Report Generator",
  description:
    "Upload any reference report template (PDF, DOCX, DOC), extract its exact formatting and structure, and generate new reports that preserve visual identity.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-50 text-slate-900 antialiased">{children}</body>
    </html>
  );
}

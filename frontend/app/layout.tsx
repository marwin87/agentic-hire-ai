import type { Metadata } from "next";
import { Geist } from "next/font/google";
import Sky from "@/components/mission/Sky";
import { ThemeProvider } from "@/context/theme";
import "./globals.css";

const geist = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "AgenticHire AI",
  description: "Autonomous multi-agent job application system",
};

const themeBootstrapScript = `
(function() {
  try {
    var theme = localStorage.getItem("theme");
    if (theme !== "light" && theme !== "dark" && theme !== "cyber") {
      theme = "dark";
    }
    document.documentElement.setAttribute("data-theme", theme);
  } catch {
    document.documentElement.setAttribute("data-theme", "dark");
  }
})();
`;

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={`${geist.variable} h-full`} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeBootstrapScript }} />
      </head>
      <body className="min-h-full">
        <Sky />
        <ThemeProvider>{children}</ThemeProvider>
      </body>
    </html>
  );
}

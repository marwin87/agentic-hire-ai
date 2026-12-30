import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { ViewTransition } from "react";
import UserMenu from "@/components/UserMenu";
import NavLinks from "@/components/NavLinks";
import LlmGate from "@/components/LlmGate";
import ThemeToggle from "@/components/ThemeToggle";
import { ToastProvider } from "@/components/Toasts";
import { LlmStatusProvider } from "@/context/llm-status";
import { WorkflowStateProvider } from "@/context/workflow-state";
import { ACCESS_TOKEN_COOKIE } from "@/lib/api";

function decodeJwtEmail(token: string): string | undefined {
  try {
    const payload = token.split(".")[1];
    const decoded = Buffer.from(payload, "base64url").toString("utf-8");
    const { email } = JSON.parse(decoded) as { email?: string };
    return email;
  } catch {
    return undefined;
  }
}

export default async function DashboardLayout({ children }: { children: React.ReactNode }) {
  const cookieStore = await cookies();
  const token = cookieStore.get(ACCESS_TOKEN_COOKIE)?.value;
  if (!token) {
    redirect("/login");
  }

  const email = decodeJwtEmail(token);

  return (
    <WorkflowStateProvider>
      <ToastProvider>
        <header className="top">
          <nav className="wrap" aria-label="Main">
            <span className="logo">
              Agentic Hire <b>AI</b>
            </span>
            <NavLinks className="desk" />
            <span className="spacer" />
            <ThemeToggle />
            <UserMenu email={email} />
          </nav>
        </header>
        <LlmStatusProvider>
          <LlmGate>
            <ViewTransition>{children}</ViewTransition>
          </LlmGate>
        </LlmStatusProvider>
        <nav className="tabbar" aria-label="Main, mobile">
          <NavLinks />
        </nav>
      </ToastProvider>
    </WorkflowStateProvider>
  );
}

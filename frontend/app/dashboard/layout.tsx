import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { ViewTransition } from "react";
import LogoutButton from "@/components/LogoutButton";
import NavLinks from "@/components/NavLinks";
import ThemeToggle from "@/components/ThemeToggle";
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
      <div className="min-h-screen flex flex-col overflow-x-clip">
        <nav className="px-8 py-3.5 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-6">
            <span className="uppercase tracking-[0.28em] font-light">
              Agentic<b className="text-accent">Hire</b> AI
            </span>
            <NavLinks />
          </div>
          <div className="flex items-center gap-4">
            <ThemeToggle />
            <LogoutButton email={email} />
          </div>
        </nav>
        <main className="max-w-[1320px] mx-auto px-6 pt-2 pb-16 w-full">
          <ViewTransition>{children}</ViewTransition>
        </main>
      </div>
    </WorkflowStateProvider>
  );
}

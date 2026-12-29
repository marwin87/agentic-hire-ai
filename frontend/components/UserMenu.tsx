"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

// The account has no name of its own, so the part before "@" stands in for it
export default function UserMenu({ email }: { email?: string }) {
  const router = useRouter();
  const [loading, setLoading] = useState(false);
  const name = email?.split("@")[0] || "Account";

  async function handleLogout() {
    setLoading(true);
    await fetch("/api/auth/logout", { method: "POST" }).catch(() => undefined);
    router.push("/login");
    router.refresh();
  }

  return (
    <>
      <button
        type="button"
        className="user"
        popoverTarget="user-menu"
        aria-label={`Account: ${name}`}
      >
        <span className="initial" aria-hidden="true">
          {name[0].toUpperCase()}
        </span>
        <span className="user-name">{name}</span>
        <span aria-hidden="true">▾</span>
      </button>
      {/* native popover: closes on Escape and on a click outside */}
      <div id="user-menu" popover="auto" className="user-menu">
        <div className="who">
          <b>{name}</b>
          <span className="muted">{email}</span>
        </div>
        <button type="button" className="item" onClick={handleLogout} disabled={loading}>
          <svg
            viewBox="0 0 24 24"
            width="18"
            height="18"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9" />
          </svg>
          {loading ? "Signing out…" : "Sign out"}
        </button>
      </div>
    </>
  );
}

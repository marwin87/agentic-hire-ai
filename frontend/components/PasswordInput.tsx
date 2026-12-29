"use client";

import { useState, type ComponentProps } from "react";

type PasswordInputProps = Omit<ComponentProps<"input">, "type" | "className"> & {
  // names the button, e.g. "password" gives "Show password"
  name: string;
};

export default function PasswordInput({ name, ...inputProps }: PasswordInputProps) {
  const [visible, setVisible] = useState(false);

  return (
    <div className="relative">
      <input
        {...inputProps}
        name={name}
        type={visible ? "text" : "password"}
        className="w-full rounded-lg border border-border-strong bg-surface-alt py-2.5 pl-4 pr-11 text-sm focus:border-accent focus:outline-none focus:ring-2 focus:ring-ring"
      />
      <button
        type="button"
        onClick={() => setVisible(!visible)}
        aria-label={`${visible ? "Hide" : "Show"} ${name}`}
        className="absolute inset-y-0 right-0 flex items-center rounded-r-lg px-3 text-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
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
          <path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z" />
          <circle cx="12" cy="12" r="3" />
          {visible && <path d="M3 3l18 18" />}
        </svg>
      </button>
    </div>
  );
}

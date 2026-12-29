import { NextRequest } from "next/server";
import { proxyWithAuth } from "@/lib/backend";

export async function DELETE() {
  return proxyWithAuth("/api/jobs", { method: "DELETE" });
}

export async function GET(request: NextRequest) {
  const { searchParams } = new URL(request.url);
  const query = new URLSearchParams({
    page: searchParams.get("page") ?? "1",
    page_size: searchParams.get("page_size") ?? "10",
  });
  return proxyWithAuth(`/api/jobs?${query}`);
}

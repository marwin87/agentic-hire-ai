import { proxyWithAuth } from "@/lib/backend";

export async function GET() {
  return proxyWithAuth("/api/search/status");
}

import { NextRequest } from "next/server";
import { proxyWithAuth } from "@/lib/backend";

export async function POST(request: NextRequest) {
  return proxyWithAuth("/api/upload_cv", { method: "POST", body: await request.formData() });
}

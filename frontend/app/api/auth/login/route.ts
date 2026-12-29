import { NextRequest } from "next/server";
import { requestTokens } from "@/lib/backend";

export async function POST(request: NextRequest) {
  return requestTokens("/api/login", await request.json());
}

import { NextRequest } from "next/server";
import { requestTokens } from "@/lib/backend";

export async function POST(request: NextRequest) {
  return requestTokens("/api/signup", await request.json());
}

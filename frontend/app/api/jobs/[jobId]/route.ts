import { NextRequest } from "next/server";
import { proxyWithAuth } from "@/lib/backend";

export async function DELETE(
  _request: NextRequest,
  { params }: { params: Promise<{ jobId: string }> },
) {
  const { jobId } = await params;
  return proxyWithAuth(`/api/jobs/${encodeURIComponent(jobId)}`, { method: "DELETE" });
}

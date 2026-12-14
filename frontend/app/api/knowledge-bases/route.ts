import { NextResponse } from "next/server";

export const runtime = "nodejs";

export async function GET() {
  const fastApiUrl = process.env.FASTAPI_URL?.trim().replace(/\/+$/, "");
  if (!fastApiUrl) {
    return NextResponse.json(
      { detail: "The frontend server is missing FASTAPI_URL." },
      { status: 500 },
    );
  }

  try {
    const upstream = await fetch(`${fastApiUrl}/knowledge-bases`, { cache: "no-store" });
    const payload: unknown = await upstream.json().catch(() => null);
    if (!upstream.ok || !Array.isArray(payload)) {
      return NextResponse.json(
        { detail: `FastAPI returned HTTP ${upstream.status}.` },
        { status: upstream.ok ? 500 : upstream.status },
      );
    }
    return NextResponse.json(payload);
  } catch (error) {
    console.error("Unable to reach FastAPI /knowledge-bases:", error);
    return NextResponse.json(
      { detail: "Unable to reach the FastAPI service." },
      { status: 500 },
    );
  }
}

import { NextResponse } from "next/server";

function unconfiguredResponse() {
  return NextResponse.json(
    {
      detail:
        "FastAPI backend is not connected to this Vercel deployment. Set BACKEND_URL in Vercel Environment Variables to your deployed FastAPI backend URL.",
    },
    { status: 503 }
  );
}

export async function GET() {
  return unconfiguredResponse();
}

export async function POST() {
  return unconfiguredResponse();
}

export async function PUT() {
  return unconfiguredResponse();
}

export async function DELETE() {
  return unconfiguredResponse();
}

export async function PATCH() {
  return unconfiguredResponse();
}

import { Suspense } from "react";
import BookingDetails from "@/components/BookingDetails";

async function BookingContent({ params }: { params: Promise<{ code: string }> }) {
  const { code } = await params;
  return <BookingDetails code={code} />;
}

export default function BookingPage({ params }: { params: Promise<{ code: string }> }) {
  return <Suspense fallback={<main className="mx-auto w-full max-w-3xl flex-1 animate-pulse px-4 py-12"><div className="h-80 rounded-2xl bg-white" /></main>}><BookingContent params={params} /></Suspense>;
}

import { Suspense } from "react";
import TripBooking from "@/components/TripBooking";

async function TripContent({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <TripBooking tripId={Number(id)} />;
}

export default function TripPage({ params }: { params: Promise<{ id: string }> }) {
  return <Suspense fallback={<main className="mx-auto w-full max-w-5xl flex-1 animate-pulse px-4 py-10"><div className="h-96 rounded-2xl bg-white" /></main>}><TripContent params={params} /></Suspense>;
}

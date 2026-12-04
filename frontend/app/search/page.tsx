import { Suspense } from "react";
import SearchResults from "@/components/SearchResults";
import { offsetKarachiDate } from "@/lib/format";

type SearchParams = Promise<{ from?: string; to?: string; date?: string }>;

async function SearchContent({ searchParams }: { searchParams: SearchParams }) {
  const params = await searchParams;
  const from = params.from ?? "";
  const to = params.to ?? "";
  const date = params.date || (from && to ? offsetKarachiDate(1) : "");
  return <SearchResults key={`${from}:${to}:${date}`} from={from} to={to} date={date} />;
}

export default function SearchPage({ searchParams }: { searchParams: SearchParams }) {
  return (
    <Suspense
      fallback={
        <main className="mx-auto w-full max-w-6xl flex-1 animate-pulse px-4 py-10">
          <div className="h-48 rounded-2xl bg-white" />
        </main>
      }
    >
      <SearchContent searchParams={searchParams} />
    </Suspense>
  );
}

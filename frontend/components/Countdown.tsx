"use client";

import { useEffect, useRef, useState } from "react";

export default function Countdown({
  untilIso,
  onExpire,
}: {
  untilIso: string;
  onExpire?: () => void;
}) {
  const [left, setLeft] = useState(() => msLeft(untilIso));
  const onExpireRef = useRef(onExpire);

  useEffect(() => {
    onExpireRef.current = onExpire;
  }, [onExpire]);

  useEffect(() => {
    let fired = false;
    const id = setInterval(() => {
      const ms = msLeft(untilIso);
      setLeft(ms);
      if (ms <= 0 && !fired) {
        fired = true;
        clearInterval(id);
        onExpireRef.current?.();
      }
    }, 250);
    return () => clearInterval(id);
  }, [untilIso]);

  if (left <= 0) return <span className="font-semibold text-red-600">Hold expired</span>;

  const sec = Math.ceil(left / 1000);
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return (
    <span className="font-mono font-semibold text-held">
      {m}:{s.toString().padStart(2, "0")} remaining
    </span>
  );
}

function msLeft(untilIso: string) {
  return new Date(untilIso).getTime() - Date.now();
}

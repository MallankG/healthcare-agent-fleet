"use client";
import { Suspense } from "react";
import { Book } from "@/components/screens/patient";

export default function P() {
  return (
    <Suspense>
      <Book />
    </Suspense>
  );
}

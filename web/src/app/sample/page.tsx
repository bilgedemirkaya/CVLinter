import type { Metadata } from "next";
import { CvApp } from "@/components/CvApp";

export const metadata: Metadata = {
  title: "Sample report",
  description:
    "A fictional engineer's CV, checked by Cvlinter: what software reads, what to fix, what they could earn, and a job match.",
};

export default function SamplePage() {
  return <CvApp sample />;
}

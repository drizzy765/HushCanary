import { LandingPage } from "@/components/landing-page";
import { buildLandingProof, loadBenchmarks } from "@/lib/benchmarks";
import type { LandingProof } from "@/lib/benchmarks";

export default async function HomePage() {
  let proof: LandingProof | null = null;
  try {
    const { offline, deepseek } = await loadBenchmarks();
    proof = buildLandingProof(offline, deepseek);
  } catch {
    proof = null;
  }
  return <LandingPage proof={proof} />;
}

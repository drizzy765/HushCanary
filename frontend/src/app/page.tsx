import { existsSync } from "node:fs";
import path from "node:path";

import { LandingPage } from "@/components/landing-page";
import { buildLandingProof, loadBenchmarks } from "@/lib/benchmarks";
import type { LandingProof } from "@/lib/benchmarks";
import { loadLandingMainnetProof, type LandingMainnetProof } from "@/lib/mainnet-proof";

function showcaseVideo(): string | null {
  const media = path.join(process.cwd(), "public", "media");
  if (existsSync(path.join(media, "hushcanary-5plus5.webm"))) {
    return "/media/hushcanary-5plus5.webm";
  }
  if (existsSync(path.join(media, "hushcanary-5plus5.mp4"))) {
    return "/media/hushcanary-5plus5.mp4";
  }
  return null;
}

export default async function HomePage() {
  let proof: LandingProof | null = null;
  let mainnetProof: LandingMainnetProof | null = null;
  try {
    const { offline, deepseek } = await loadBenchmarks();
    proof = buildLandingProof(offline, deepseek);
  } catch {
    proof = null;
  }
  try {
    mainnetProof = await loadLandingMainnetProof();
  } catch {
    mainnetProof = null;
  }
  return (
    <LandingPage proof={proof} mainnetProof={mainnetProof} videoSrc={showcaseVideo()} />
  );
}

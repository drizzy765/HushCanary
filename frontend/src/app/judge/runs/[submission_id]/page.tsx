import { RunResult } from "@/components/run-result";

export default async function JudgeRunPage({
  params,
}: {
  params: Promise<{ submission_id: string }>;
}) {
  const { submission_id } = await params;
  return <RunResult submissionId={submission_id} />;
}

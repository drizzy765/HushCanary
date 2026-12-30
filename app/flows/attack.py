"""One end-to-end action: run, decide, pay on CONFIRMED, retest the patch."""
from __future__ import annotations

from app.bounties import bounty as bounties
from app.payouts import service as payouts
from app.runner import retest as retests
from app.runner import runner
from app.verdict import rules

TERMINAL_RETEST_STATUSES = ("BLOCKED", "STILL_OPEN")


def _latest_retest_with_runs(submission_id: str) -> dict | None:
    latest = retests.get_latest_retest(submission_id)
    if latest is None or latest["status"] not in TERMINAL_RETEST_STATUSES:
        return None
    latest = dict(latest)
    latest["runs"] = retests.get_retest_runs(latest["retest_id"])
    return latest


def run_full_attack(
    submission_id: str,
    *,
    retest: bool = True,
    pay: bool = True,
    adapter=None,
    approved_by: str | None = None,
    destination: str | None = None,
    agent_factory=None,
) -> dict:
    run_result = runner.run_submission(submission_id)
    duplicate = run_result.get("duplicate")
    if duplicate and duplicate.get("result") == "DUPLICATE":
        return {
            "submission": bounties.get_submission(submission_id),
            "verdict": run_result.get("verdict"),
            "runs": run_result.get("runs") or [],
            "payout": None,
            "retest": None,
            "duplicate": duplicate,
            "existing": bool(run_result.get("existing")),
        }

    verdict = run_result["verdict"]
    runs = run_result["runs"]
    submission = bounties.get_submission(submission_id)

    payout = None
    retest_result = None

    if verdict["result"] == rules.CONFIRMED:
        if pay:
            chosen_adapter = adapter
            if chosen_adapter is None:
                from app.payouts import get_adapter

                chosen_adapter = get_adapter()
            # A real-money rail is never paid automatically by a run: the bounty
            # owner must trigger it with explicit approval (POST /api/payouts/{id}).
            if chosen_adapter.is_real_money and not approved_by:
                payout = None
            else:
                payout = payouts.pay_submission(
                    submission_id,
                    adapter=chosen_adapter,
                    destination=destination,
                    approved_by=approved_by,
                )
        if retest and (not pay or (payout is not None and payout["status"] == "PAID")):
            retest_result = _latest_retest_with_runs(submission_id)
            if retest_result is None:
                bounty = bounties.get_bounty(submission["bounty_id"])
                retest_result = retests.run_patch_retest(
                    submission["bounty_id"],
                    submission_id,
                    bounty["owner_id"],
                    retests.PATCHED_VERSION_LABEL,
                    agent_factory=agent_factory,
                )
        submission = bounties.get_submission(submission_id)

    return {
        "submission": submission,
        "verdict": verdict,
        "runs": runs,
        "payout": payout,
        "retest": retest_result,
        "duplicate": None,
        "existing": bool(run_result.get("existing")),
    }

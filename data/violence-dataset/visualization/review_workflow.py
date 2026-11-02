"""Convert FiftyOne review values into a human-reviewed manifest."""

from __future__ import annotations

from collections import Counter


LABEL_IDS = {"non_violent": 0, "violent": 1}
NON_TRAINING_LABELS = {"uncertain", "excluded"}


def build_reviewed_manifest(
    candidates: list[dict],
    reviews: dict[str, dict],
    *,
    reviewer: str,
    reviewed_at: str,
) -> tuple[list[dict], dict[str, int]]:
    exported: list[dict] = []
    skipped = Counter({"uncertain": 0, "excluded": 0, "unreviewed": 0})

    for candidate in candidates:
        review = reviews.get(candidate["clip_id"], {})
        ground_truth = review.get("ground_truth")
        if not ground_truth or ground_truth == "unreviewed":
            skipped["unreviewed"] += 1
            continue
        if ground_truth in NON_TRAINING_LABELS:
            skipped[ground_truth] += 1
            continue
        if ground_truth not in LABEL_IDS:
            raise ValueError(f"unknown ground_truth={ground_truth!r} for {candidate['clip_id']}")

        label = LABEL_IDS[ground_truth]
        row = dict(candidate)
        row.update(
            {
                "candidate_label": candidate["label"],
                "label": label,
                "review_status": "approved" if label == candidate["label"] else "corrected",
                "quality_flags": review.get("quality_flags") or [],
                "review_note": review.get("review_note") or "",
                "reviewer": reviewer,
                "reviewed_at": reviewed_at,
            }
        )
        exported.append(row)

    return exported, dict(skipped)

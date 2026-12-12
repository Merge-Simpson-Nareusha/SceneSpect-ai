"""OCR 원문과 교정 제안의 JSON·CSV 저장. 영상·원문 자막은 수정하지 않는다."""
import csv

from .spellcheck import has_suggestion
from .utils import save_json, timestamp


STATUS_NAMES = {"suggestion": "수정 제안", "review_required": "문구 변경 검토",
                "no_suggestion": "수정 제안 없음", "not_checked": "검수 미완료"}


def display_subtitles(segments):
    """터미널에서 인접한 공백 변형을 최초 추출 문구로 한 번만 표시한다."""
    displayed = []
    previous_key = None
    for segment in segments:
        key = "".join(segment["text"].split())
        if key == previous_key and segment["start"] - displayed[-1]["end"] <= .05:
            displayed[-1]["end"] = segment["end"]
        else:
            displayed.append(dict(segment))
        previous_key = key
    return displayed


def review_rows(rows):
    """인접한 같은 철자 제안은 한 번 표시하고 전체 기록은 보존한다."""
    combined = []
    previous_key = None
    for row in rows:
        if not has_suggestion(row):
            previous_key = None
            continue
        if all(change["type"] == "spacing" for change in row["changes"]):
            key = (row["text"], row["suggested_text"])
        else:
            key = ("".join(row["text"].split()), "".join(row["suggested_text"].split()))
        if previous_key == key and row["start"] - combined[-1]["end"] <= .05:
            previous = combined[-1]
            combined[-1] = {**previous, "end": row["end"]}
        else:
            combined.append(row)
        previous_key = key
    return combined


def describe_changes(changes):
    descriptions = []
    for change in changes:
        original, replacement = change["original"], change["replacement"]
        if change["type"] == "spacing":
            descriptions.append(f'공백 {change["start"] + 1}번째 위치 {original!r} → {replacement!r}')
        elif not original:
            descriptions.append(f'{replacement.strip()!r} 추가 제안')
        elif not replacement:
            descriptions.append(f'{original.strip()!r} 삭제 제안')
        else:
            descriptions.append(f'{original.strip()!r} → {replacement.strip()!r}')
    return " / ".join(descriptions)


def _save_csv(path, header, rows):
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)
    temporary.replace(path)


def save_result(result, destination):
    destination.mkdir(parents=True, exist_ok=True)
    save_json(destination / "subtitles.json", result)
    _save_csv(destination / "subtitles.csv", ["시작 시간", "종료 시간", "추출한 자막"],
              ([timestamp(s["start"]), timestamp(s["end"]), s["text"]] for s in result["segments"]))
    _save_csv(destination / "proofreading.csv",
              ["시작 시간", "종료 시간", "OCR 원문", "수정 제안", "변경 부분", "상태", "확인 필요", "설명"],
              ([timestamp(row["start"]), timestamp(row["end"]), row["text"],
                row["suggested_text"],
                describe_changes(row["changes"]),
                STATUS_NAMES[row["status"]], row["review_required"], row["reason"]]
               for row in review_rows(result.get("proofreading", []))))

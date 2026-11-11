"""숏 구간이 바뀐 클립의 임시 라벨을 새 숏으로 옮긴다(시간 겹침 기준).
python tools/remap_labels.py --data data/korean-eval --old data/korean-eval/shots.old.json   # 새 숏은 --data/shots.json"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

from fusion.ablation import _same_shots  # noqa: E402

REMAP_MARK = "[재대응]"
CHECK_MARK = "[재대응·확인필요]"


def _overlap(a, b):
    return max(0, min(a["end_ms"], b["end_ms"]) - max(a["start_ms"], b["start_ms"]))


def remap_clip(old_shots, new_shots, old_labels):
    """새 숏마다 겹침이 가장 긴 쪽 라벨을 쓴다. 폭력/비폭력이 섞여 겹치면 시간이 더 긴 쪽을 따르고 확인 메모를 붙인다.
    사람이 고친 라벨(source=human)은 human-remap으로 표시해 다시 확인하게 한다."""
    out = {}
    for ns in new_shots:
        ov = [(_overlap(ns, os_), os_["shot_id"]) for os_ in old_shots]
        ov = [(t, sid) for t, sid in ov if t > 0]
        if not ov:
            raise ValueError(f"겹치는 이전 숏이 없다: {ns['shot_id']}")
        vio = sum(t for t, sid in ov if old_labels[sid]["violent"])
        non = sum(t for t, sid in ov if not old_labels[sid]["violent"])
        pool = [(t, sid) for t, sid in ov if old_labels[sid]["violent"] == (vio >= non)]
        src = old_labels[max(pool)[1]]
        mixed = vio > 0 and non > 0
        out[ns["shot_id"]] = {
            "violent": vio >= non and vio > 0,
            "kind": src["kind"] if vio >= non and vio > 0 else "none",
            "source": "human-remap" if src["source"] == "human" else "ai-remap",
            "note": (CHECK_MARK if mixed else REMAP_MARK) + " " + src.get("note", ""),
        }
    return out


def remap_all(old_shots, new_shots, labels, tol_ms=100):
    """숏이 달라진 클립만 옮긴다. 같은 클립은 라벨을 그대로 둔다. 달라진 클립 ID 목록도 함께 반환한다."""
    out, changed = dict(labels), []
    for cid, new in new_shots.items():
        if _same_shots(new, old_shots.get(cid), tol_ms):
            continue
        out[cid] = remap_clip(old_shots[cid], new, labels[cid])
        changed.append(cid)
    return out, changed


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, default=Path("data/korean-eval"))
    p.add_argument("--old", type=Path, required=True, help="바뀌기 전 shots.json")
    a = p.parse_args()
    load = lambda path: json.loads(Path(path).read_text(encoding="utf-8"))
    labels, new, old = load(a.data / "labels.json"), load(a.data / "shots.json"), load(a.old)
    out, changed = remap_all(old, new, labels)
    (a.data / "labels.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    from label_server import export_all

    export_all(a.data)
    print(f"재대응 {len(changed)}개 클립: {' '.join(changed)}")


if __name__ == "__main__":
    main()

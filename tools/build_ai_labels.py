"""ai_labels_data.AI → labels.json (임시 라벨). 이미 사람이 고친 숏은 덮어쓰지 않는다.  python tools/build_ai_labels.py --data data/korean-eval"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def expand(text):
    """'10-14,17' → {10,...,14,17}"""
    out = set()
    for part in filter(None, (text or "").split(",")):
        lo, _, hi = part.partition("-")
        out |= set(range(int(lo), int(hi or lo) + 1))
    return out


def build_labels(shots, ai):
    """클립마다 AI 판단을 숏 라벨로 펼친다. 판단 기록이 없는 클립은 조용히 false로 채우지 않고 거부한다."""
    out = {}
    for cid, clip_shots in shots.items():
        if cid not in ai:
            raise ValueError(f"AI 라벨링 안 된 클립: {cid}")
        a = ai[cid]
        true, unsure, sport = expand(a.get("true")), expand(a.get("unsure")), expand(a.get("sport"))
        out[cid] = {}
        for s in clip_shots:
            n = int(s["shot_id"][1:])
            kind = a.get("kind", "action_staged") if n in true else ("combat_sport" if n in sport else "none")
            # WHY: 사용자 결정으로 격투 스포츠(sport)도 폭력으로 센다. kind는 combat_sport로 남겨 나중에 걸러낼 수 있게 한다.
            mark = "[불확실] " if n in unsure and not a.get("note", "").startswith("[불확실]") else ""
            out[cid][s["shot_id"]] = {"violent": n in true or n in sport, "kind": kind, "source": "ai", "note": mark + a.get("note", "")}
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, default=Path("data/korean-eval"))
    a = p.parse_args()
    from ai_labels_data import AI

    manifest = json.loads((a.data / "manifest.json").read_text(encoding="utf-8"))
    shots = json.loads((a.data / "shots.json").read_text(encoding="utf-8"))
    shots = {m["clip_id"]: shots[m["clip_id"]] for m in manifest}  # 지워진 클립의 숏은 버린다.
    path = a.data / "labels.json"
    old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    new = build_labels(shots, AI)
    for cid, row in old.items():
        for sid, entry in row.items():
            if entry.get("source") == "human" and cid in new and sid in new[cid]:
                new[cid][sid] = entry
    path.write_text(json.dumps(new, ensure_ascii=False, indent=1), encoding="utf-8")
    (a.data / "shots.json").write_text(json.dumps(shots, ensure_ascii=False, indent=1), encoding="utf-8")
    from label_server import export_all

    export_all(a.data)  # fusion.ablation 입력(labels/Kxxx.json)
    print(f"클립 {len(new)}개, 숏 {sum(map(len, new.values()))}개 → {path}")


if __name__ == "__main__":
    main()

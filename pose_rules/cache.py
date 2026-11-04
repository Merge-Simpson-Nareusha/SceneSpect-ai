"""클립별 keypoint 추출 결과를 pickle로 캐시. 임계값 탐색 시 YOLO를 다시 돌리지 않기 위함."""
import pickle
from pathlib import Path

from .extract import extract_frames


def load_or_extract(video_path, model_path, cache_dir, target_fps=10.0, device=None):
    """반환: (frames, dt). 캐시 키는 파일명 + 모델명 + fps (ponytail: 영상 내용 변경은 감지 안 함)."""
    # CONSTRAINT: 키가 파일명(stem) 기반이라 다른 폴더의 같은 이름 클립이 충돌한다. 최신 문서의 최종 실행은 전체 경로 해시 키를 썼으나 여기에는 반영되지 않았다.
    path = Path(cache_dir) / f"{Path(video_path).stem}.{Path(model_path).stem}.{target_fps:g}fps.pkl"
    if path.exists():
        return pickle.loads(path.read_bytes())
    result = extract_frames(video_path, model_path, target_fps, device)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(pickle.dumps(result))
    return result

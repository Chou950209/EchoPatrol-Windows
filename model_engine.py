"""Separate model download and two-class ONNX inference."""
import hashlib
from pathlib import Path
import numpy as np

REPO = 'Limitless-8/spectra-aasist3-int8-audio-deepfake'
FILE = 'spectra-aasist3-int8-dynamic.onnx'
EXPECTED_SHA256 = '444f832d306a2be4f823119f84e698e8821db6a1aab248593d4b05b7a9a48108'


def load_session():
    import onnxruntime as ort
    from huggingface_hub import hf_hub_download
    path = Path(hf_hub_download(repo_id=REPO, filename=FILE))
    checksum = hashlib.sha256()
    with path.open('rb') as file:
        for piece in iter(lambda: file.read(1024 * 1024), b''):
            checksum.update(piece)
    if checksum.hexdigest() != EXPECTED_SHA256:
        raise RuntimeError('模型雜湊不符合預期。請檢查權重版本與下載完整性，勿跳過檢查。')
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    session = ort.InferenceSession(str(path), sess_options=options, providers=['CPUExecutionProvider'])
    assert session.get_inputs()[0].name == 'wav', 'ONNX input not wav'
    assert session.get_outputs()[0].name == 'logits', 'ONNX output not logits'
    return session


def spoof_score(session, window: np.ndarray) -> float:
    logits = np.asarray(session.run(['logits'], {'wav': window})[0], dtype=np.float64).reshape(-1)
    if logits.shape != (2,) or not np.all(np.isfinite(logits)):
        raise ValueError('ONNX 回傳不符合兩分類輸出規格。')
    e = np.exp(logits - logits.max())
    # Model card: class 1 = bona fide; class 0 = spoof.
    return float(e[0] / e.sum())

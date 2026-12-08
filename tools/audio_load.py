import subprocess
import numpy as np
import imageio_ffmpeg


def load_audio(path, sr=16000):
    """Decode any audio/video file to mono float32 at sr using bundled ffmpeg."""
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin", "-v", "error", "-i", path,
           "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()

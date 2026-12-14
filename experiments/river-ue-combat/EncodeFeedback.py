"""Encode the uncut 30 Hz UE feedback test. Requires PyAV and libx264."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys

import av


def encode(folder: Path, target: Path):
    report = json.loads((folder / "complete.json").read_text(encoding="utf-8-sig"))
    if (report.get("test"), report["fixedStepHz"], report["frames"], report["continuous"]) != ("Sequence", 30, 420, True):
        raise ValueError("Expected a complete RiverCombat feedback sequence")
    if target.exists():
        raise FileExistsError(target)
    source_hash = hashlib.sha256()
    with av.open(str(target), "w", options={"movflags": "+faststart"}) as dst:
        track = dst.add_stream("libx264", rate=30)
        track.width, track.height, track.pix_fmt = 1600, 900, "yuv420p"
        track.options = {"crf": "16", "preset": "fast", "threads": "8"}
        track.codec_context.colorspace = track.codec_context.color_range = 1
        track.codec_context.color_primaries = track.codec_context.color_trc = 1
        for i in range(report["frames"]):
            path = folder / f"fx-{i:04}.png"
            source_hash.update(hashlib.sha256(path.read_bytes()).digest())
            with av.open(str(path)) as src:
                frame = next(src.decode(video=0))
                if (frame.width, frame.height) != (track.width, track.height):
                    raise ValueError(path)
                frame = frame.reformat(format="yuv420p", dst_colorspace="ITU709", dst_color_range="MPEG")
                frame.pict_type = av.video.frame.PictureType.NONE
                frame.pts, frame.time_base = i, Fraction(1, 30)
                for packet in track.encode(frame):
                    dst.mux(packet)
        for packet in track.encode():
            dst.mux(packet)

    with av.open(str(target)) as movie:
        stream = movie.streams.video[0]
        decoded = sum(1 for _ in movie.decode(video=0))
        if (stream.width, stream.height, stream.average_rate, decoded) != (1600, 900, 30, report["frames"]):
            raise ValueError("Video validation failed")
    report.update(decoded=decoded, sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
                  frameDigestChain=source_hash.hexdigest(), audio=False)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    encode(Path(sys.argv[1]), Path(sys.argv[2]))

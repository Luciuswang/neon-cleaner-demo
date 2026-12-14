"""Encode the native UE frames as captured. No extra grading, artificial motion or frame interpolation."""
from pathlib import Path
from fractions import Fraction
import hashlib, io, json, sys
import av
import numpy as np

def encode(folder,target):
    assert not target.exists()
    info=json.loads((folder/'complete.json').read_text(encoding='utf8'))
    frames=info['frames']
    assert info['mode']=='Motion' and len(frames)==len(info['time'])>1
    frame_hashes={};samples=[]
    still=[];all_deltas=[];prev=None
    with av.open(str(target),'w',options={'movflags':'+faststart'}) as out:
        v=out.add_stream('libx264',rate=24)
        v.width,v.height,v.pix_fmt=3840,2160,'yuv420p'
        v.codec_context.colorspace=1
        v.codec_context.color_range=1
        v.codec_context.color_primaries=1
        v.codec_context.color_trc=1
        v.options={'crf':'16','preset':'fast','threads':'10','maxrate':'110M','bufsize':'152M'}
        for i,key in enumerate(sorted(frames)):
            assert key=='frame_%04d.png'%i and frames[key]==[3840,2160]
            path=folder/key
            data=path.read_bytes()
            frame_hashes[key]=hashlib.sha256(data).hexdigest()
            # Some UE PNG exporters append unused bytes after the IEND chunk.
            data=data.rstrip(b'\0')
            assert data.endswith(b'IEND\xaeB\x60\x82')
            with av.open(io.BytesIO(data)) as src:
                img=next(src.decode(video=0))
                assert (img.width,img.height)==(3840,2160)
                arr=img.to_ndarray(format='rgb24')
                assert arr[::6,::6].std()>12.0
                samples.append(arr[::24,::24,:].copy())
                # Screen-space change only. Does not imply physical fluid validation.
                if prev is not None:
                    prev_center=prev[1200:1980:3,1280:2700:3]
                    curr_center=arr[1200:1980:3,1280:2700:3]
                    d=round(float(np.abs(prev_center.astype(np.int16)-curr_center).mean()),4)
                    all_deltas.append(d)
                    if i>len(frames)*.8:still.append(d)
                prev=arr
                # PNG frames carry an I-frame hint. Let x264 predict across frames.
                # The PNG decoder tags RGBA full-range. Use an explicit limited
                # range Rec.709 conversion so the H.264 stream has matching tags.
                rgb=av.VideoFrame.from_ndarray(arr,format='rgb24')
                img=rgb.reformat(format='yuv420p',dst_colorspace='ITU709',dst_color_range='MPEG')
                img.pict_type=av.video.frame.PictureType.NONE
                img.pts=i;img.time_base=Fraction(1,24)
                for packet in v.encode(img):out.mux(packet)
        for packet in v.encode():out.mux(packet)
    with av.open(str(target)) as movie:
        track=movie.streams.video[0]
        assert (track.width,track.height,track.average_rate)==(3840,2160,24)
        errors=[];keyframes=0
        for i,img in enumerate(movie.decode(video=0)):
            keyframes+=int(img.key_frame)
            decoded=img.to_ndarray(format='rgb24',src_colorspace='ITU709')[::24,::24,:]
            errors.append(float(np.abs(decoded.astype(np.int16)-samples[i]).mean()))
        n=len(errors)
        assert n==len(frames)
        assert max(errors)<12, max(errors)
    summary=dict(frames=n,fps=24,width=3840,height=2160,unique=len(set(frame_hashes.values())),
       meanDeltaOnFinalHold=float(np.mean(still)),deltaAcrossShot=all_deltas,
       meanRGBError=float(np.mean(errors)),worstFrameMeanRGBError=max(errors),keyframes=keyframes,
       sha256=hashlib.sha256(target.read_bytes()).hexdigest(),sources=frame_hashes)
    target.with_suffix('.json').write_text(json.dumps(summary,indent=1))
    print(n,summary['unique'],summary['meanDeltaOnFinalHold'],summary['sha256'])

if __name__=='__main__':encode(Path(sys.argv[1]),Path(sys.argv[2]))

"""Stage private copies of the owned map and installed UE resources. Never update existing art."""
from pathlib import Path
import hashlib
import shutil
import sys

PROJECT = Path(__file__).resolve().parent
ENGINE = Path(sys.argv[1]) if len(sys.argv)>1 else Path(r"C:\Program Files\Epic Games\UE_5.8")
ART = PROJECT.parent / "river-ue-art" / "Content"
TEMPLATES = ENGINE / "Templates" / "TemplateResources"
DEST = PROJECT / "Content"

def digest(p):
    with p.open('rb') as f:
        h = hashlib.sha256()
        for block in iter(lambda:f.read(1024*1024), b''):
            h.update(block)
        return h.hexdigest()

def stage():
    sources = {folder:ART/folder for folder in ("RiverArt","RiverNative","RiverConcept","RiverAstra")}
    sources["Characters"] = TEMPLATES / "High/Characters/Content"
    sources["Weapons"] = TEMPLATES / "Standard/Weapons/Content"
    if DEST.resolve().parent != PROJECT:
        raise RuntimeError("Content must be a local directory, not a link")
    need = []
    for name, source in sources.items():
        files = [p for p in source.rglob('*') if p.is_file() and p.suffix in {'.uasset','.umap','.ubulk','.uexp'}]
        if not files:
            raise FileNotFoundError(f"Missing content. Check UE templates / Git LFS: {source}")
        for p in files:
            with p.open('rb') as f:
                if f.read(31).startswith(b'version https://git-lfs'):
                    raise ValueError(f'Run git lfs pull first: {p.name}')
            target = DEST / name / p.relative_to(source)
            if target.resolve() != target:
                raise ValueError(f"Refusing linked destination {target}")
            if target.exists():
                if digest(target) != digest(p):
                    raise ValueError(f'Preserved local edits in {target}. Move modified content aside before staging.')
            else:
                need.append((p,target))
    for p,t in need:
        t.parent.mkdir(parents=True,exist_ok=True)
        with p.open("rb") as src,t.open("xb") as dst:
            shutil.copyfileobj(src,dst,1024*1024)
        if digest(p)!=digest(t):
            raise IOError(t)
    fingerprint = digest(DEST/'RiverAstra/L_RiverVillage_Astra.umap')
    (PROJECT / "Saved").mkdir(exist_ok=True)
    (PROJECT / "Saved/RiverStaged.txt").write_text(fingerprint + "\n", encoding="ascii")
    print(f"{len(need)} packages copied. Independent map SHA256: {fingerprint}")

if __name__ == "__main__":
    stage()

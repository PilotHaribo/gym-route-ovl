"""Offline experimental packages. The existing pinned archive supplies only Runtime/."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from route import APP_NAME, VERSION

PIN = "41fe88d83e2489f7116c6c052fb4fa19aabf964574b36043d287c29f077d7a66"
COMMON = ["app.py","route.py","state.py","vision.py","leadscan.py","README.txt","snapshot.json",
          "prehistoric.json","guides.json","Prehistoric 5.pdf","tessdata/eng.traineddata",
          "requirements.txt","RELEASE.md"]


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def build(parent,runtime,platform):
    archive = parent/f"{APP_NAME}-{VERSION}-{platform}.zip"
    files = COMMON + sorted(f"licenses/{f.name}" for f in (ROOT/"licenses").iterdir() if f.is_file())
    files += ["gym-route-ovl.cmd","launch.py"] if platform=="Windows" else ["start-linux.sh"]
    hashes={}
    with zipfile.ZipFile(archive,"w") as bundle:
        def add(name,data):
            info=zipfile.ZipInfo(APP_NAME+"/"+name)
            info.create_system=3
            info.external_attr=(0o100755 if name.endswith(".sh") else 0o100644)<<16
            bundle.writestr(info,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=5)
            hashes[info.filename]=hashlib.sha256(data).digest()

        for name in files:
            data=(ROOT/name).read_bytes()
            if name.endswith((".py",".txt",".json",".md",".sh",".cmd")):
                data=data.replace(b"\r\n",b"\n")
                if name.endswith(".cmd"):
                    data=data.replace(b"\n",b"\r\n")
            add(name,data)
        if platform=="Windows":
            with zipfile.ZipFile(runtime) as old:
                for name in sorted(old.namelist()):
                    if name.startswith("StarryRoute/Runtime/"):
                        add(name.split("/",1)[1],old.read(name))
    with zipfile.ZipFile(archive) as check:
        for name,digest in hashes.items():
            if hashlib.sha256(check.read(name)).digest()!=digest:
                raise ValueError(f"Package verification failed for {name}")
        print(platform,len(hashes),"entries verified")
    return archive


def smoke(archive):
    with tempfile.TemporaryDirectory(prefix="gym route smoke ") as directory:
        with zipfile.ZipFile(archive) as z:
            z.extractall(directory)
        cwd=Path(directory)/APP_NAME
        env={k:v for k,v in os.environ.items() if not k.startswith(("QT_","PYTHON"))}
        env["USERPROFILE"]=env["HOME"]=directory
        for phase in ("save","restore"):
            subprocess.run([str(cwd/"Runtime"/"python.exe"),"-B",str(ROOT/"smoke.py"),phase],
                           cwd=cwd,env=env,timeout=60,check=True)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--runtime",type=Path,default=ROOT.parent/"outputs/StarryRoute-1.3-Windows.zip")
    parser.add_argument("--out",type=Path,default=ROOT/"dist")
    parser.add_argument("--smoke",action="store_true")
    args=parser.parse_args()
    if checksum(args.runtime)!=PIN:
        raise ValueError("Unexpected portable runtime archive")
    args.out.mkdir(parents=True,exist_ok=True)
    windows=build(args.out,args.runtime,"Windows")
    linux=build(args.out,args.runtime,"Linux")
    hashes="".join(f"{checksum(f)}  {f.name}\n" for f in (windows,linux))
    (args.out/"SHA256SUMS.txt").write_text(hashes,encoding="ascii",newline="\n")
    print(hashes,flush=True)
    if args.smoke:
        if os.name!="nt":
            raise RuntimeError("Run the Windows smoke check on Windows")
        smoke(windows)


if __name__=="__main__":
    main()

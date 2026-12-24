"""Download only fixed publisher URLs and enforce the existing lock files."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import build_opener,HTTPRedirectHandler,Request

ALLOWED={"dhsprogram.com","www.dhsprogram.com","earthquake.usgs.gov"}


class FixedRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,url):
        if urlsplit(url).scheme!="https" or urlsplit(url).netloc not in ALLOWED:
            raise ValueError("Unexpected publisher redirect")
        return super().redirect_request(req,fp,code,msg,headers,url)


def acquire(directory, assets):
    directory.mkdir(parents=True,exist_ok=True)
    opener=build_opener(FixedRedirect())
    for name,item in assets:
        url=item["url"]
        parsed=urlsplit(url)
        if Path(name).name!=name or parsed.scheme!="https" or parsed.netloc not in ALLOWED:
            raise ValueError("Blocked publisher source")
        maximum=item["bytes"]
        if not 0<maximum<=64*1024*1024:
            raise ValueError("Source size outside limits")
        target=directory/name
        if target.exists():
            with target.open("rb") as file:
                data=file.read(maximum+1)
        else:
            with opener.open(Request(url,headers={"User-Agent":"ZENIK evaluation research/1.0"}),timeout=50) as response:
                data=response.read(maximum+1)
        if len(data)!=maximum or sha256(data).hexdigest()!=item["sha256"]:
            raise ValueError(f"Source bytes changed for {name}; use the preserved original local copy")
        if not target.exists():
            with target.open("xb") as file:file.write(data)
        print(name,"verified")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("dataset",choices=["rag","usgs"])
    parser.add_argument("directory",type=Path)
    args=parser.parse_args()
    if args.dataset=="rag":
        data=json.loads(Path("benchmarks/rag/final_manifest.json").read_text(encoding="utf8"))
        acquire(args.directory,[(item["file"],item) for item in data])
    else:
        data=json.loads(Path("benchmarks/usgs/sources.json").read_text(encoding="utf8"))
        acquire(args.directory,[("events."+fmt,data[fmt]) for fmt in ("csv","quakeml")])

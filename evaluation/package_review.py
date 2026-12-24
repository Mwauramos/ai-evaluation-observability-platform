"""Assemble a clean review snapshot from explicitly checked release directories."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile

ROOT_FILES = {
    "README.md","Dockerfile","requirements.txt","requirements-dev.txt",
    ".env.example",".dockerignore",".gitignore",".gitattributes"
}
DIRECTORIES = {".github","benchmarks","docs","eval_platform","evaluation","reports","tests","visuals"}
TEXT = {".py",".md",".txt",".json",".jsonl",".sha256",".csv",".yml",".js",".html",".css",".example",""}
BINARY = {".png"}
SECRET = (
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|AKIA[A-Z0-9]{16})\b"),
    re.compile(r"(?im)^[ \t]*(?:EVAL_ADMIN_TOKEN|OPENAI_API_KEY|PINECONE_API_KEY)[ \t]*=[ \t]*[^\s#]+"),
    re.compile(r"(?i)\b[A-Z]:[\\/]Users[\\/]"),
)


def manifest(root):
    found = {root / name for name in ROOT_FILES}
    for folder in DIRECTORIES:
        found.update(path for path in (root/folder).rglob("*")
                     if path.is_file() and not {"__pycache__",".pytest_cache"}.intersection(path.parts))
    names = set()
    for path in found:
        name = path.relative_to(root)
        if path.is_symlink() or path.suffix.lower() not in TEXT | BINARY or path.stat().st_size > 5_000_000:
            raise ValueError("Unexpected release file: "+name.as_posix())
        if name.as_posix() in names:
            raise ValueError("Duplicate release filename")
        names.add(name.as_posix())
        if path.suffix in TEXT:
            body = path.read_text(encoding="utf8")
            if path.name!="package_review.py" and any(pattern.search(body) for pattern in SECRET):
                raise ValueError("Sensitive release material: "+name.as_posix())
            if path.suffix==".md":
                for target in re.findall(r"\]\(([^()]+)\)",body):
                    if not target.startswith(("https://","#")):
                        absolute=(path.parent/target.split("#")[0]).resolve()
                        if not absolute.is_relative_to(root) or not absolute.is_file():
                            raise ValueError("Missing Markdown reference: "+name.as_posix()+" → "+target)
    return sorted(names)


def build(root, output):
    names=manifest(root)
    output.parent.mkdir(parents=True,exist_ok=True)
    with ZipFile(output,"w",ZIP_DEFLATED,compresslevel=6) as archive:
        for name in names:
            archive.write(root/name,name)
    with ZipFile(output) as archive:
        assert archive.namelist()==names and archive.testzip() is None
        for name in names:
            assert archive.read(name)==(root/name).read_bytes()
    digest=sha256(output.read_bytes()).hexdigest()
    output.with_suffix(".sha256").write_text(f"{digest}  {output.name}\n",encoding="ascii")
    (output.parent/"release-inventory.txt").write_text(
        "".join(sha256((root/name).read_bytes()).hexdigest()+"  "+name+"\n" for name in names),encoding="utf8")
    print(f"{len(names)} files verified. SHA-256 {digest}")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("archive",type=Path)
    args=parser.parse_args()
    build(Path.cwd().resolve(),args.archive)

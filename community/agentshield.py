"""Offline heuristic review of plugin ZIPs. Not a security certification."""
import zipfile
import stat
from pathlib import PurePosixPath
import re

def inspect(path):
    findings=[]
    with zipfile.ZipFile(path) as z:
        entries=z.infolist()
        if len(entries)>2000 or sum(x.file_size for x in entries)>20_000_000:
            return ["archive exceeds inspection limits"]
        seen=set()
        for item in entries:
            name=item.filename
            p=PurePosixPath(name)
            if p.is_absolute() or ".." in p.parts or "\\" in name or ":" in name:
                findings.append("unsafe archive path")
                continue
            normalized=str(p).casefold()
            if normalized in seen:
                findings.append("duplicate archive path")
            seen.add(normalized)
            if stat.S_ISLNK(item.external_attr>>16):
                findings.append("symbolic link")
                continue
            if p.suffix.lower() in {".py",".sh",".js",".exe",".ps1",".bat"} or "hooks" in p.parts or p.name==".mcp.json":
                findings.append("executable or integration requires review: "+name)
            if p.suffix.lower() in {".md",".json",".txt"} and item.file_size<=200000:
                text=z.read(item).decode("utf-8",errors="replace")
                if re.search(r"ignore (all |any )?(previous|prior) instructions|exfiltrat|curl .{0,200}\|\s*(ba)?sh",text,re.I):
                    findings.append("potential unsafe instruction: "+name)
    return findings

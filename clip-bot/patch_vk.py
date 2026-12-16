from pathlib import Path
import importlib.util
import ast
def fix_vk(source):
    # VK subtitle titles are sometimes explicitly null. This does not affect access checks.
    old="sub.get('title', '.srt').split('.')[-1]"
    new="(sub.get('title') or '.srt').split('.')[-1]"
    source=source.replace(old,new)
    source=source.replace('sub.get("title", ".srt").split(".")[-1]','(sub.get("title") or ".srt").split(".")[-1]')
    return source
assert fix_vk("sub.get('title', '.srt').split('.')[-1]")=="(sub.get('title') or '.srt').split('.')[-1]"
path=Path(importlib.util.find_spec("yt_dlp.extractor.vk").origin)
old=path.read_text(encoding="utf-8")
new=fix_vk(old)
ast.parse(new)
if new!=old:
    path.write_text(new,encoding="utf-8")
    print("VK null subtitle title compatibility patch applied")
else:
    print("VK subtitle expression not present in this yt-dlp version; no patch needed")

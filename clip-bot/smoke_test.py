import tempfile, subprocess, os
from pathlib import Path
os.environ.pop("BOT_TOKEN",None); os.environ.pop("BOT-TOKEN",None)
from app import ff, probe, clip, picture, tc, even, allowed, app
assert allowed("https://youtu.be/example") and not allowed("https://youtube.com.evil.example/a")
assert tc(31500)=="00:00:31,500" and even(150)==[0,30,60,90,120]
assert picture("home").read(2)==b"\xff\xd8"
with tempfile.TemporaryDirectory() as t:
    d=Path(t); src=d/"input.mp4"; output=d/"output.mp4"; srt=d/"subs.srt"
    ff("-f","lavfi","-i","testsrc2=s=320x240:r=15","-t","2","-c:v","libx264","-threads","1",src)
    srt.write_text("1\n00:00:00,000 --> 00:00:01,900\nТест субтитров\n",encoding="utf-8")
    clip(src,0,output,srt)
    dur,audio,w,h=probe(output)
    assert (w,h)==(1080,1920) and dur>1.8
with app.test_client() as client:
    assert client.get("/healthz").json["version"]=="2.0.0"
    assert client.get("/upload/invalid").status_code==410
print("CLIP STUDIO smoke tests passed")

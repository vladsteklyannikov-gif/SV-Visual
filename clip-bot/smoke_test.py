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
    assert client.get("/healthz").json["version"]=="3.2.0"
    assert client.get("/upload/invalid").status_code==410
print("CLIP STUDIO smoke tests passed")

import app as module
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp); src=p/"input.mp4"; ad=p/"small-ad.mp4"
    module.ff("-f","lavfi","-i","testsrc2=size=320x240:rate=15","-f","lavfi","-i","sine=frequency=440:sample_rate=48000","-t","2","-c:v","libx264","-threads","1","-c:a","aac",src)
    module.ff("-f","lavfi","-i","color=c=red:s=160x90:r=15","-f","lavfi","-i","sine=frequency=880:sample_rate=48000","-t","1","-c:v","libx264","-threads","1","-c:a","aac",ad)
    sent=[]
    module.sendvideo=lambda chat,path,caption:sent.append(path)
    module.insert(1,src,ad,p)
    assert len(sent)==1
    dur,audio,w,h=module.probe(sent[0])
    assert (w,h)==(320,240) and 2.8<dur<3.3 and audio
    assert 8<module.probe(Path("/app/banner.mp4"))[0]<10
print("Overlay and embedded banner tests passed")

with module.app.test_client() as client:
    assert client.get("/healthz").json["upload_max_bytes"]==2147483648
    import time
    ticket=module.make_upload_ticket(987,"cut",ttl=120)
    prefix="/upload/"+ticket
    assert client.get(prefix+"/status").json["offset"]==0
    assert client.post(prefix+"?offset=0&total=2147483649",data=b"abc").status_code==413
    response=client.post(prefix+"?offset=0&total=6",data=b"abc")
    assert response.status_code==200 and response.json["offset"]==3
    assert client.post(prefix+"?offset=0&total=6",data=b"abc").json["offset"]==3
    assert client.get(prefix+"/status").json["offset"]==3
    Path(module.partial_uploads.pop(ticket)["path"]).unlink()
print("2 GiB chunk upload tests passed")

assert module.section_starts({},150)==[30,45,60,75,90]
assert module.section_starts({"heatmap":[{"start_time":s,"end_time":s+30,"value":1} for s in (10,50,90,130,170)]},220)==[44,69.5,95,120.5,146]
try:
    module.platform_error("HTTP Error 403")
except module.PlatformAccessError: pass
else: raise AssertionError("Access denial not classified")
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp); video=p/"merged.mkv"
    module.ff("-f","lavfi","-i","testsrc2=s=320x240:r=15","-t","2","-c:v","libx264","-threads","1",video)
    proc=subprocess.CompletedProcess([],0,stdout=(__import__("json").dumps(str(video))+"\n").encode(),stderr=b"")
    assert module.downloaded_path(proc,p)==video
print("Section selection and final media path tests passed")

assert module.normalize_link("https://youtu.be/0vvI_H0_YhE?si=test")=="https://www.youtube.com/watch?v=0vvI_H0_YhE"
assert module.normalize_link("https://www.youtube.com/shorts/0vvI_H0_YhE")=="https://www.youtube.com/watch?v=0vvI_H0_YhE"
assert module.allowed("https://vk.ru/video-1_2")
from PIL import Image
for mode in ("home","ai","banner","cut"):
    im=Image.open(module.picture(mode))
    assert im.size==(1200,675)
print("NEOPY artwork and link normalization tests passed")

with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp); source=p/"source.mp4"; output=p/"copy.mp4"
    module.ff("-f","lavfi","-i","testsrc2=s=160x90:r=10","-t","35","-c:v","libx264","-preset","ultrafast","-threads","1","-g","10",source)
    duration,w,h=module.copy_clip(source,2,output)
    assert 29<=duration<=31 and (w,h)==(160,90)
    delivered=[]
    old_sendvideo,old_send=module.sendvideo,module.send
    try:
        module.sendvideo=lambda chat,path,caption: delivered.append((chat,caption,path.exists(),module.probe(path)[2:]))
        module.send=lambda *args:None
        from unittest.mock import patch as mock_patch
        artifact=module.encode_express(source,0,9,p,False)
        assert module.probe(artifact[0])[2:]==(1080,1920)
        def fast_fixture(src,start,i,folder,audio):
            sub=folder/f"clip{i}"; sub.mkdir()
            out=sub/"fixture.mp4"
            import shutil
            shutil.copyfile(artifact[0],out)
            return out,"1080x1920",sub
        with mock_patch.object(module,"encode_express",side_effect=fast_fixture):
            module.render_batch(1,source,module.even(35),p,False,express=True)
        assert len(delivered)==5 and all(x[2] and x[3]==(1080,1920) for x in delivered)
    finally:
        module.sendvideo, module.send=old_sendvideo,old_send
print("Express vertical crop and five-clip pipeline tests passed")

assert any(button["callback_data"]=="ai_express" for row in module.back("ai")["inline_keyboard"] for button in row)
assert any(button["callback_data"]=="upload_ai_express" for row in module.back("ai_express")["inline_keyboard"] for button in row)
from unittest.mock import patch
with patch.object(module,"video_metadata",return_value=({},150)), patch.object(module,"download_url",return_value=Path("mock.mp4")), patch.object(module,"probe",return_value=(150,False,1280,720)), patch.object(module,"render_batch") as batch, patch.object(module,"send"):
    module.work(1,"ai_express","https://youtu.be/0vvI_H0_YhE",None)
    assert batch.call_args.kwargs["express"] is True
    assert batch.call_args.args[2]==[30,45,60,75,90]
print("AI express routing and link processing tests passed")

with module.app.test_client() as client:
    first=module.make_upload_ticket(12345,"banner")
    second=module.make_upload_ticket(12345,"banner")
    assert first!=second
    module.partial_uploads.clear()
    # Both links are still valid with no in-memory issuance records.
    for token in (first,second):
        assert client.get("/upload/"+token).status_code==200
        assert client.get("/upload/"+token+"/status").json["offset"]==0
        assert client.get("/upload/"+token+"/status/").status_code==200
        assert module.read_upload_ticket(token)[:2]==(12345,"banner")
    assert client.get("/upload/"+first+"x").status_code==410
    assert client.get("/upload/"+module.make_upload_ticket(12345,"banner",ttl=-1)).status_code==410
print("Stateless signed upload links and expiration tests passed")

with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp); source=p/"source.mp4"
    module.ff("-f","lavfi","-i","testsrc2=s=160x90:r=10","-t","2","-c:v","libx264","-threads","1",source)
    def synthetic_subs(src,start,folder,audio):
        assert audio is True
        path=folder/"subs.srt"
        path.write_text("1\n00:00:00,000 --> 00:00:01,900\nРусские субтитры\n",encoding="utf-8")
        return path
    with patch.object(module,"subs",side_effect=synthetic_subs) as speech, patch.object(module,"clip",wraps=module.clip) as render:
        output,caption,sub=module.encode_express(source,0,1,p,True)
        assert speech.call_count==1 and render.call_args.args[3]==sub/"subs.srt"
        assert module.probe(output)[2:]==(1080,1920)
        assert "Русские субтитры" in caption
    with patch.object(module,"subs",side_effect=RuntimeError("test transcription error")):
        output,caption,sub=module.encode_express(source,0,2,p,True)
        assert "Субтитры не удалось создать" in caption
        assert module.probe(output)[2:]==(1080,1920)
print("Express subtitle burn-in and failure handling tests passed")

with patch.object(module,"video_metadata",return_value=({},1200)), patch.object(module,"download_section",return_value=Path("mock.mp4")), patch.object(module,"probe",return_value=(31,True,1280,720)), patch.object(module,"encode_express",return_value=("output","caption","folder")) as encode, patch.object(module,"deliver_one"), patch.object(module,"send"):
    module.work(1,"ai_express","https://youtu.be/0vvI_H0_YhE",None)
    assert encode.call_count==5
    assert all(call.args[4] is True for call in encode.call_args_list)
print("AI express range subtitle routing tests passed")

with module.app.test_client() as client:
    ticket=module.make_upload_ticket(998,"banner")
    prefix="/upload/"+ticket
    assert client.get(prefix+"/status").json["chunk_size"]==1048576
    block=b"x"*(1024*1024+64)
    total=len(block)+3
    r=client.post(prefix+f"?offset=0&total={total}&length={len(block)}",data=block,content_type="application/octet-stream")
    assert r.status_code==200 and r.json["offset"]==len(block)
    with patch.object(module,"submit",side_effect=[False,True]) as submit:
        r=client.post(prefix+f"?offset={len(block)}&total={total}&length=3",data=b"end",content_type="application/octet-stream")
        assert r.status_code==429
        assert client.get(prefix+"/status").json["offset"]==total
        r=client.post(prefix+"?finish=1")
        assert r.status_code==200 and r.json["complete"]
        assert submit.call_args.kwargs=={"notify":False,"keep_on_failure":True}
        assert client.post(prefix+"?finish=1").json["complete"]
        assert submit.call_count==2
        path=Path(module.partial_uploads.pop(ticket)["path"])
        assert path.stat().st_size==total
        path.unlink()
print("Browser upload larger than 1 MiB, queue retry and idempotent completion tests passed")

assert "2160" in module.source_formats(True)[0] and "1080" in module.source_formats(True)[1]
with patch.object(module,"ff") as ff_mock:
    module.clip(Path("source.mp4"),0,Path("clip.mp4"),None,hq=True)
    args=ff_mock.call_args.args
    assert "18" in args and "-crf" in args and "12M" in args and "192k" in args
    assert "lanczos" in args[args.index("-vf")+1]
    assert "1800k" not in args and "ultrafast" not in args
with patch.object(module,"video_metadata",return_value=({},150)), patch.object(module,"download_url",return_value=Path("mock.mp4")) as dl, patch.object(module,"probe",return_value=(150,False,1280,720)), patch.object(module,"render_batch"), patch.object(module,"send"):
    module.work(1,"ai_express","https://youtu.be/0vvI_H0_YhE",None)
    assert dl.call_args.kwargs["hq"] is True
print("HQ source selection and encoder settings tests passed")

assert module.upload_limit("ai_express")==module.upload_limit("banner")==21474836480
assert module.upload_limit("ai")==module.upload_limit("cut")==module.upload_limit("express")==2147483648
with module.app.test_client() as client:
    for mode in ("ai_express","banner"):
        token=module.make_upload_ticket(777,mode)
        prefix="/upload/"+token
        assert client.get(prefix+"/status").json["max_bytes"]==21474836480
        assert b"MAX=21474836480" in client.get(prefix).data
        assert module.read_upload_ticket(token)[2]-time.time()>86000
        assert client.post(prefix+"?offset=0&total=21474836481",data=b"abc").status_code==413
        from collections import namedtuple
        Disk=namedtuple("Disk","total used free")
        with patch.object(module.shutil,"disk_usage",return_value=Disk(100*1024**3,0,100*1024**3)):
            assert client.post(prefix+"?preflight=1&total=21474836480").status_code==200
        with patch.object(module.shutil,"disk_usage",return_value=Disk(1,1,0)):
            assert client.post(prefix+"?preflight=1&total=21474836480").status_code==507
    token=module.make_upload_ticket(777,"cut")
    assert client.get("/upload/"+token+"/status").json["max_bytes"]==2147483648
print("Mode-specific 20 GiB limits, extended tickets and disk preflight tests passed")

import studio
assert len(studio.OPTIONS)>=20
assert studio.snapshot(999)["format"]=="9:16"
assert studio.FORMATS["1:1"]==(1080,1080)
assert module.upload_limit("banner_pro")==21474836480
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp); src=p/"source.mp4"; sub=p/"studio"; sub.mkdir()
    module.ff("-f","lavfi","-i","testsrc2=s=320x240:r=15","-f","lavfi","-i","sine=frequency=440:sample_rate=48000","-t","2","-c:v","libx264","-threads","1","-c:a","aac",src)
    profile=dict(studio.DEFAULT,format="1:1",color="vivid",clean=True,upscale=True,viral=False,subtitles=False)
    output=studio.render_clip(module,src,0,2,sub,True,profile)
    assert module.probe(output)[2:]==(1080,1080)
    assert studio.choose(module,src,60,False,dict(studio.DEFAULT,viral=False,count=3,length=15))==[(0.0,None),(22.5,None),(45.0,None)]
    with patch.object(module,"send") as msg:
        studio.show(module,123,0)
        assert module.modes[123]=="studio"
        assert studio.callback(module,123,"st_0_format")
        assert studio.snapshot(123)["format"]=="16:9"
print("Studio PRO profile, custom cuts and real render tests passed")

# Middle-zone guarantees: opening/closing peaks cannot win, even with no metadata.
for duration in (30,40,60,150,300,1200,7200):
    starts=module.section_starts({"heatmap":[{"start_time":0,"end_time":30,"value":9999},{"start_time":duration-30,"end_time":duration,"value":9999}]},duration)
    assert len(starts)==5 and starts==sorted(starts)
    assert all(0<=s<=duration-30+.001 for s in starts)
    if duration>=50:
        assert starts[0]>=duration*.2-.001 and starts[-1]+30<=duration*.8+.001
    if duration>=250: assert all(y-x>=30-.001 for x,y in zip(starts,starts[1:]))
with patch.object(studio,"activity_score",side_effect=lambda a,src,dur,audio,start,length: 100 if int(start)%2==0 else 0):
    moments=module.smart(Path("mock.mp4"),1200,False)
    assert len(moments)==5 and moments[0]>=240 and moments[-1]+30<=960
    assert all(y-x>=30 for x,y in zip(moments,moments[1:]))
assert module.timestamp(3661)=="01:01:01"
print("Middle-zone selection, opening exclusion, diversity and timestamp tests passed")

import miniapp, hashlib, hmac, json
from urllib.parse import urlencode
fake_token="local-test-token"
def signed(uid=456,age=0):
    fields={"auth_date":str(int(time.time())-age),"user":json.dumps({"id":uid,"first_name":"test"}),"query_id":"fixture"}
    key=hmac.new(b"WebAppData",fake_token.encode(),hashlib.sha256).digest()
    fields["hash"]=hmac.new(key,"\n".join(f"{k}={fields[k]}" for k in sorted(fields)).encode(),hashlib.sha256).hexdigest()
    return urlencode(fields)
assert miniapp.authenticate(signed(),fake_token)==456
assert miniapp.authenticate(signed(age=4000),fake_token) is None
assert miniapp.authenticate(signed()+"&user=x",fake_token) is None
assert miniapp.authenticate(signed().replace("fixture","tampered"),fake_token) is None
with module.app.test_client() as client, patch.object(module,"TOKEN",fake_token):
    assert client.get("/mini").status_code==200
    assert client.post("/mini/api",json={"action":"state"}).status_code==401
    headers={"X-Telegram-Init-Data":signed()}
    state=client.post("/mini/api",json={"action":"state"},headers=headers)
    assert state.status_code==200 and state.json["limits"]["ai_express"]==20
    assert client.post("/mini/api",json={"action":"save","profile":{"count":99}},headers=headers).status_code==400
    res=client.post("/mini/api",json={"action":"upload","mode":"studio","profile":{"count":3,"length":15}},headers=headers)
    assert res.status_code==200
    token=res.json["url"].rsplit("/",1)[1]
    assert module.read_upload_ticket(token)[:2]==(456,"studio")
    payload=module.UPLOAD_SIGNER.loads(token)
    assert payload["p"]["count"]==3 and payload["p"]["length"]==15
    with patch.object(module,"submit",return_value=True) as submit:
        res=client.post("/mini/api",json={"action":"link","mode":"studio","profile":{"count":3},"url":"https://youtu.be/example"},headers=headers)
        assert res.status_code==200 and submit.call_args.args[0]==456 and submit.call_args.args[3]["count"]==3
print("Telegram Mini App authentication, settings and upload routing tests passed")

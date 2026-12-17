import os, json, time, hmac, hashlib, subprocess, tempfile, shutil, threading, queue, re, math, logging, secrets
from pathlib import Path
from io import BytesIO
from urllib.parse import urlparse
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from array import array
import requests
from flask import Flask, request, abort, Response, send_file
from itsdangerous import URLSafeTimedSerializer, BadData
from requests_toolbelt.multipart.encoder import MultipartEncoder
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import studio
import miniapp
logging.basicConfig(level=logging.INFO)
TOKEN=(os.getenv("BOT_TOKEN") or os.getenv("BOT-TOKEN") or "").strip()
BASE="https://api.telegram.org/bot"+TOKEN
SECRET=hmac.new(TOKEN.encode(),b"clipstudio-hook",hashlib.sha256).hexdigest()
PUBLIC=os.getenv("RENDER_EXTERNAL_URL","").rstrip("/")
MAX=20*1024*1024
UPLOAD_MAX=2*1024*1024*1024
LARGE_UPLOAD_MAX=20*1024*1024*1024
LARGE_UPLOAD_MODES=("ai_express","banner","banner_pro")
def upload_limit(mode): return LARGE_UPLOAD_MAX if mode in LARGE_UPLOAD_MODES else UPLOAD_MAX
def upload_gb(mode): return upload_limit(mode)//(1024**3)
CHUNK_MAX=8*1024*1024
CHUNK_DEFAULT=1024*1024
UPLOAD_TTL=7200
LARGE_UPLOAD_TTL=86400
partial_uploads={}
DISK_RESERVE=512*1024*1024
VERSION="3.2.0"
platform_cooldowns={}

RESULT_DIR=Path("/tmp/clipstudio-results"); RESULT_DIR.mkdir(exist_ok=True)
results={}

app=Flask(__name__)
app.config["MAX_CONTENT_LENGTH"]=1024*1024
jobs=queue.Queue(3); updates=queue.Queue(100)
modes={}; banners={}; busy=set(); seen=set(); order=deque(); lock=threading.Lock()
FONT="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
UPLOAD_MODES=("ai","cut","banner","express","ai_express","studio","banner_pro")
# Stable signing key survives Render process restarts; distinct from the Telegram webhook secret.
UPLOAD_SIGNER=URLSafeTimedSerializer(hmac.new(TOKEN.encode(),b"clipstudio-upload-v1",hashlib.sha256).hexdigest() if TOKEN else secrets.token_hex(32),salt="upload-ticket-v1",signer_kwargs={"digest_method":hashlib.sha256})
upload_slots=threading.BoundedSemaphore(1)
def make_upload_ticket(chat,mode,ttl=None,profile=None):
    if ttl is None: ttl=LARGE_UPLOAD_TTL if mode in LARGE_UPLOAD_MODES else UPLOAD_TTL
    if mode not in UPLOAD_MODES: raise ValueError("Invalid upload mode")
    payload={"c":int(chat),"m":mode,"e":int(time.time())+ttl,"n":secrets.token_urlsafe(18)}
    if profile is not None: payload["p"]=profile
    return UPLOAD_SIGNER.dumps(payload)
def read_upload_ticket(ticket):
    if len(ticket)>1024: return None
    try:
        p=UPLOAD_SIGNER.loads(ticket,max_age=LARGE_UPLOAD_TTL)
        chat,mode,expires=p["c"],p["m"],p["e"]
        if type(chat) is not int or chat<=0 or mode not in UPLOAD_MODES or type(expires) is not int or expires<=time.time(): return None
        return chat,mode,expires
    except (BadData,KeyError,TypeError,ValueError): return None
def cleanup_uploads():
    # Caller holds lock; skip active writes.
    if not upload_slots.acquire(blocking=False): return
    try:
        now=time.time()
        for key,st in list(partial_uploads.items()):
            if st.get("expires",0)<=now:
                partial_uploads.pop(key,None)
                if not st.get("complete"): Path(st["path"]).unlink(missing_ok=True)
    finally: upload_slots.release()
def api(method,data=None,files=None):
    try:
        r=requests.post(BASE+"/"+method,data=data or {},files=files,timeout=(15,180)).json()
    except Exception: raise RuntimeError("Telegram недоступен.")
    if not r.get("ok"): raise RuntimeError("Telegram: "+str(r.get("description","ошибка"))[:180])
    return r["result"]
def menu():
    rows=([ [{"text":"📱 NEOPY Mini App","web_app":{"url":PUBLIC+"/mini"}}] ] if PUBLIC.startswith("https://") else [])
    return {"inline_keyboard":rows+[[{"text":"🤖 ИИ нарезка","callback_data":"ai"}],[{"text":"🎦 Баннер","callback_data":"banner"}],[{"text":"🎬 Нарезка","callback_data":"cut"}],[{"text":"💎 STUDIO PRO","callback_data":"studio_menu"}],[{"text":"📂 NEOPY Cloud","callback_data":"studio_history"}]]}
def back(mode=""):
    rows=[]
    if mode in UPLOAD_MODES: rows.append([{"text":"📤 Загрузить большой файл","callback_data":"upload_"+mode}])
    if mode=="banner": rows.append([{"text":"🎦 Banner PRO","callback_data":"studio_banner"}])
    if mode in ("ai","cut","express","ai_express"): rows.append([{"text":"💎 Настроить в Studio PRO","callback_data":"studio_menu"}])
    if mode=="cut": rows.append([{"text":"⚡ Экспресс 9:16","callback_data":"express"}])
    if mode=="ai": rows.append([{"text":"⚡ ИИ Экспресс","callback_data":"ai_express"}])
    if mode=="ai_express": rows.append([{"text":"🤖 ИИ с субтитрами","callback_data":"ai"}])
    if mode=="express": rows.append([{"text":"🎬 Нарезка с субтитрами","callback_data":"cut"}])
    rows.append([{"text":"🏠 Главное меню","callback_data":"home"}])
    return {"inline_keyboard":rows}
def send(chat,text,k=None):
    d={"chat_id":chat,"text":text}
    if k: d["reply_markup"]=json.dumps(k,ensure_ascii=False)
    return api("sendMessage",d)
SCREENS={
"home":("CLIP STUDIO","ТВОЯ ВИДЕОСТУДИЯ","00",(60,190,255),(145,85,255),"⚡ CLIP STUDIO | VIDEO LAB\n\nТвоя монтажная студия прямо в Telegram!\n\n🤖 ИИ нарезка — видео по ссылке, автоматический отбор активных моментов.\n🎦 Баннер — рекламная пауза ровно в середине видео.\n🎬 Нарезка — пять вертикальных клипов с субтитрами.\n\n✨ Full HD • 9:16 • MP4\n👇 Выбери инструмент:"),
"ai":("AI CLIPS","ИНТЕЛЛЕКТУАЛЬНАЯ НАРЕЗКА","01",(145,85,255),(35,223,236),"🤖 ИИ НАРЕЗКА | SMART CUT\n\n🔗 Отправь ссылку YouTube, VK Видео, Rutube, Vimeo или другой поддерживаемой площадки.\n⚡ Отбор моментов из центральной части видео по движению и звуку; пять разнесённых участков.\n📱 5 клипов × 30 секунд • 1080×1920 • MP4.\n💬 Whisper распознаёт речь. Для иностранной речи выполняется перевод на русский через внешний сервис при его доступности.\n📩 Получи клипы в этот чат по очереди.\n\n⚠️ От 30 секунд до 2 часов. Загружай только видео, на обработку которых имеешь права. Если площадка запрещает скачивание, загрузи свой исходник через кнопку ниже."),
"banner":("BANNER LAB","РЕКЛАМНАЯ ПАУЗА","02",(255,76,115),(255,167,59),"🎦 БАННЕР | AD BREAK\n\n📥 Отправь основное видео. Реклама вставляется точно на отметке 50% длительности.\n⏸ Оригинал остановится, прозвучит реклама, затем основное видео продолжится.\n🔊 Звук оригинала и рекламы сохраняется.\n🎞 Пропорции исходного видео сохраняются.\n\n🎯 Реклама NEOPY уже встроена. Отправь только основное видео. Реклама появится поверх остановленного кадра по центру; исходное разрешение сохраняется."),
"cut":("QUICK CUT","ВИДЕО В ПЯТЬ КЛИПОВ","03",(22,225,164),(34,139,255),"🎬 НАРЕЗКА | SHORTS FACTORY\n\n📥 Отправь видео или MP4-документ длительностью от 30 секунд до двух часов.\n✂️ Пять распределённых по времени роликов по 30 секунд.\n📱 1080×1920 • 9:16 • MP4 • 30 FPS.\n💬 Русские субтитры с распознаванием речи.\n📩 Пять отдельных видео прямо в чате.\n\n⚠️ Telegram ограничивает скачивание ботом файла до 20 МБ. Для больших видео нажми «Загрузить большой файл».")}
def picture(mode):
    a,b,n,_,_,_=SCREENS[mode]
    W,H=1200,675
    im=Image.new("RGB",(W,H),(4,9,7))
    glow=Image.new("RGB",(W,H),(0,0,0)); g=ImageDraw.Draw(glow)
    g.ellipse((660,-240,1440,690),fill=(0,95,48))
    g.ellipse((900,80,1300,520),fill=(36,210,100))
    g.ellipse((-380,390,500,980),fill=(0,52,29))
    im=ImageChops.add(im,glow.filter(ImageFilter.GaussianBlur(125)))
    d=ImageDraw.Draw(im)
    for x in range(0,W,60): d.line((x,0,x,H),fill=(13,40,28))
    for y in range(0,H,60): d.line((0,y,W,y),fill=(13,40,28))
    d.rounded_rectangle((36,32,1164,643),radius=40,outline=(31,101,64),width=2)
    d.line((76,32,350,32),fill=(96,255,158),width=4)
    d.rounded_rectangle((80,77,128,125),radius=12,fill=(107,255,144))
    d.line([(92,113),(92,89),(115,113),(115,89)],fill=(5,25,13),width=5,joint="curve")
    d.text((145,75),"NEOPY",font=ImageFont.truetype(FONT,43),fill=(223,255,233))
    d.text((146,123),"C L I P   S T U D I O",font=ImageFont.truetype(FONT,15),fill=(109,212,150))
    d.rounded_rectangle((987,80,1119,119),radius=19,outline=(66,192,116),width=2)
    d.ellipse((1000,93,1011,104),fill=(99,255,145))
    d.text((1021,89),"V 3.2",font=ImageFont.truetype(FONT,18),fill=(171,255,193))
    first,second={"home":("CLIP","STUDIO"),"ai":("AI","CLIPS"),"banner":("BANNER","LAB"),"cut":("QUICK","CUT")}[mode]
    d.text((77,208),first,font=ImageFont.truetype(FONT,90),fill=(243,255,246))
    d.text((77,301),second,font=ImageFont.truetype(FONT,90),fill=(113,255,153))
    d.text((83,424),b,font=ImageFont.truetype(FONT,24),fill=(190,224,201))
    labels={"home":("VIDEO TOOLS","20 GB*","FULL HD"),"ai":("SMART CUT","5 × 30 SEC","RU SUBS"),"banner":("OVERLAY","HIGH QUALITY","ORIGINAL SIZE"),"cut":("9:16","1080P","RU SUBS")}
    x=82
    for label in labels[mode]:
        font=ImageFont.truetype(FONT,16); w=int(d.textlength(label,font=font))+30
        d.rounded_rectangle((x,490,x+w,531),radius=17,fill=(12,38,24),outline=(52,130,80))
        d.text((x+15,502),label,font=font,fill=(146,251,174)); x+=w+12
    d.rounded_rectangle((715,180,1118,552),radius=44,fill=(8,28,18),outline=(83,238,140),width=3)
    d.rounded_rectangle((731,196,1102,536),radius=33,outline=(26,86,52),width=2)
    green=(117,255,160); pale=(213,255,224)
    if mode=="home":
        d.rounded_rectangle((817,274,1015,435),radius=25,outline=green,width=8)
        d.polygon([(890,307),(890,402),(964,354)],fill=green)
    elif mode=="ai":
        d.rounded_rectangle((842,279,990,427),radius=30,outline=green,width=7)
        for z in range(3):
            y=300+z*48
            d.line((814,y,842,y),fill=pale,width=6); d.line((990,y,1018,y),fill=pale,width=6)
        for z in range(3):
            x=864+z*51
            d.line((x,251,x,279),fill=pale,width=6); d.line((x,427,x,455),fill=pale,width=6)
        d.text((873,310),"AI",font=ImageFont.truetype(FONT,65),fill=green)
    elif mode=="banner":
        d.rounded_rectangle((806,270,1026,430),radius=19,outline=pale,width=6)
        d.rounded_rectangle((861,303,1010,397),radius=15,fill=(25,108,58),outline=green,width=5)
        d.polygon([(916,321),(916,379),(960,350)],fill=green)
    else:
        d.rounded_rectangle((844,248,989,462),radius=20,outline=green,width=7)
        for y in (303,355,407):
            d.line((860,y,973,y),fill=(60,165,101),width=4)
        d.line((808,398,1023,285),fill=pale,width=8)
        d.ellipse((782,392,819,429),outline=pale,width=6)
        d.ellipse((1014,260,1051,297),outline=pale,width=6)
    d.text((763,505),"MODULE "+n,font=ImageFont.truetype(FONT,15),fill=(124,205,149))
    d.text((83,593),"NEOPY  /  VIDEO WORKSPACE",font=ImageFont.truetype(FONT,16),fill=(91,152,112))
    d.text((985,592),n+" / 03",font=ImageFont.truetype(FONT,16),fill=(91,152,112))
    f=BytesIO(); im.save(f,format="JPEG",quality=95,subsampling=0); f.seek(0); return f
def show(chat,mode):
    caption=SCREENS[mode][-1]; k=menu() if mode=="home" else back(mode)
    try: api("sendPhoto",{"chat_id":chat,"caption":caption,"reply_markup":json.dumps(k,ensure_ascii=False)},{"photo":("section.jpg",picture(mode),"image/jpeg")})
    except RuntimeError: send(chat,caption,k)
def run(cmd,timeout=900):
    try: p=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout)
    except subprocess.TimeoutExpired: raise RuntimeError("Превышено время обработки. Попробуй короткое видео.")
    if p.returncode:
        detail=p.stderr.decode("utf-8",errors="replace")[-1400:]
        detail=re.sub(r"https?://\S+","[url]",detail)
        if TOKEN: detail=detail.replace(TOKEN,"[redacted]")
        logging.warning("Media subprocess %s failed: %s | %s",Path(cmd[0]).name,p.returncode,detail)
        raise RuntimeError("Ошибка "+Path(cmd[0]).name+": не удалось обработать медиа.")
    return p.stdout
def ff(*args,timeout=900):
    return run(["ffmpeg","-v","error","-nostdin","-y","-threads","1","-filter_threads","1","-filter_complex_threads","1",*map(str,args)],timeout)
def probe(path):
    p=json.loads(run(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(path)],60))
    v=next((x for x in p["streams"] if x.get("codec_type")=="video" and not x.get("disposition",{}).get("attached_pic")),None)
    if not v: raise RuntimeError("Нет видеодорожки.")
    dur=float(p["format"].get("duration",v.get("duration",0)))
    if not math.isfinite(dur) or not 0<dur<=7201: raise RuntimeError("Видео должно быть не длиннее двух часов.")
    return dur,any(x.get("codec_type")=="audio" for x in p["streams"]),int(v["width"]),int(v["height"])
def download(fid,path):
    info=api("getFile",{"file_id":fid})
    if info.get("file_size",0)>MAX: raise RuntimeError("Файл больше 20 МБ.")
    try:
        with requests.get("https://api.telegram.org/file/bot"+TOKEN+"/"+info["file_path"],stream=True,timeout=(15,120)) as r:
            r.raise_for_status(); n=0
            with open(path,"wb") as f:
                for block in r.iter_content(65536):
                    n+=len(block)
                    if n>MAX: raise RuntimeError("Файл больше 20 МБ.")
                    f.write(block)
    except requests.RequestException: raise RuntimeError("Не удалось скачать видео.")
def allowed(url):
    try:
        p=urlparse(url); host=(p.hostname or "").lower()
        return p.scheme in ("https","http") and not p.username and not p.password and any(host==x or host.endswith("."+x) for x in ("youtube.com","youtu.be","vk.com","vk.ru","vkvideo.ru","rutube.ru","vimeo.com","dailymotion.com","dai.ly","tiktok.com"))
    except ValueError: return False
class PlatformAccessError(RuntimeError): pass
def platform_key(url):
    host=(urlparse(url).hostname or "").lower()
    if host=="youtu.be" or host=="youtube.com" or host.endswith(".youtube.com"): return "youtube"
    if any(host==x or host.endswith("."+x) for x in ("vk.com","vk.ru","vkvideo.ru")): return "vk"
    return host
def normalize_link(url):
    from urllib.parse import parse_qs
    p=urlparse(url); key=platform_key(url)
    if key=="youtube":
        video_id=None
        if p.hostname=="youtu.be": video_id=p.path.strip("/").split("/")[0]
        elif p.path=="/watch": video_id=parse_qs(p.query).get("v",[None])[0]
        elif re.fullmatch(r"/(?:shorts|live|embed)/[^/]+/?",p.path): video_id=p.path.split("/")[2]
        if video_id and re.fullmatch(r"[A-Za-z0-9_-]{11}",video_id): return "https://www.youtube.com/watch?v="+video_id
    return url
def ytdlp_common():
    return ["yt-dlp","--ignore-config","--no-playlist","--playlist-items","1","--no-progress","--restrict-filenames","--socket-timeout","25","--retries","2","--fragment-retries","2","--concurrent-fragments","1","--js-runtimes","node:/usr/local/bin/node"]
def platform_error(s):
    low=s.lower()
    if any(x in low for x in ("sign in to confirm","not a bot","http error 403","http error 429","login required","private video","age-restricted","captcha","drm protected","geo-restricted","not available in your country")):
        raise PlatformAccessError("Площадка отклонила доступ с сервера или требует авторизацию. Загрузи разрешённый исходник через кнопку «Загрузить большой файл».")
def ytdlp_call(args,url,timeout):
    key=platform_key(url)
    if platform_cooldowns.get(key,0)>time.monotonic():
        raise PlatformAccessError("Площадка временно ограничила число запросов. Используй загрузку своего исходника; повторный запрос возможен после паузы.")
    url=normalize_link(url)
    try:
        p=subprocess.run(ytdlp_common()+args+["--",url],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout)
    except subprocess.TimeoutExpired: raise RuntimeError("Превышено время загрузки.")
    err=p.stderr.decode("utf-8","replace")
    safe=re.sub(r"https?://\S+","[url]",err[-2000:])
    if TOKEN: safe=safe.replace(TOKEN,"[redacted]")
    logging.info("yt-dlp rc=%s: %s",p.returncode,safe)
    if p.returncode:
        if "http error 429" in err.lower(): platform_cooldowns[key]=time.monotonic()+900
        platform_error(err)
    return p
def video_metadata(url):
    p=ytdlp_call(["--skip-download","--dump-single-json"],url,100)
    if p.returncode: raise RuntimeError("Не удалось получить сведения о видео. Возможно, изменился формат страницы, или видео недоступно.")
    try:
        meta=json.loads(p.stdout)
        if meta.get("entries"): meta=next(x for x in meta["entries"] if x)
        duration=float(meta.get("duration") or 0)
    except (ValueError,TypeError,StopIteration,KeyError,AttributeError): raise RuntimeError("Площадка не сообщила длительность видео.")
    if meta.get("is_live") or not 30<=duration<=7200: raise RuntimeError("Поддерживаются записанные видео от 30 секунд до 2 часов.")
    logging.info("Video metadata: duration=%.1f formats=%d",duration,len(meta.get("formats") or []))
    return meta,duration
def downloaded_path(p,folder,max_bytes=UPLOAD_MAX):
    # The print hook reports the real final name even after merging or remuxing.
    root=folder.resolve()
    paths=[]
    stdout=p.stdout.decode("utf-8","replace")
    for line in stdout.splitlines():
        try:
            name=json.loads(line)
            if isinstance(name,str): paths.append(Path(name))
        except (ValueError,TypeError): pass
    paths+=list(folder.iterdir())
    candidates=[]
    for f in paths:
        try:
            if f.resolve().parent!=root or not f.is_file() or f.suffix.lower() not in (".mp4",".webm",".mkv",".mov",".avi",".m4v",".ts",".flv",".mpeg",".mpg"): continue
            if 0<f.stat().st_size<=max_bytes: candidates.append(f)
        except OSError: continue
    for f in sorted(set(candidates),key=lambda x:x.stat().st_size,reverse=True):
        try: probe(f); return f
        except RuntimeError: continue
    logging.warning("No usable media after yt-dlp; files=%s; stdout=%s",[(f.suffix,f.stat().st_size) for f in folder.iterdir() if f.is_file()],re.sub(r"https?://\S+","[url]",stdout[-400:]))
    return None
def download_attempt(url,folder,fmt,span=None,express=False,max_bytes=UPLOAD_MAX):
    if shutil.disk_usage(folder).free<128*1024*1024: raise RuntimeError("Недостаточно места для видео.")
    for f in folder.iterdir():
        if f.is_file(): f.unlink()
    args=["--no-simulate","--print","after_move:%(filepath)j","--max-filesize",str(max_bytes),"--merge-output-format","mkv","-f",fmt,"-o",str(folder/"media.%(ext)s")]
    if span is not None:
        start,end=span
        args+=["--download-sections",f"*{start:.3f}-{end:.3f}"]
        if not express: args+=["--force-keyframes-at-cuts"]
    p=ytdlp_call(args,url,720 if span is None else 240)
    if p.returncode==0: return downloaded_path(p,folder,max_bytes)
    return None
def source_formats(hq=False):
    if hq:
        return ["bv*[height<=2160][vcodec^=avc]+ba/b[height<=2160][vcodec^=avc]/bv*[height<=2160]+ba/b[height<=2160]", "bv*[height<=1080]+ba/b[height<=1080]", "bv*[height<=720]+ba/b[height<=720]", "bv*+ba/b"]
    return ["b[height<=720]/bv*[height<=720]+ba/b","bv*[height<=480]+ba/b[height<=480]/b","w"]
def download_url(url,folder,hq=False):
    if not allowed(url): raise RuntimeError("Отправь ссылку на поддерживаемую площадку.")
    formats=source_formats(hq)
    for fmt in formats:
        try:
            src=download_attempt(url,folder,fmt,max_bytes=LARGE_UPLOAD_MAX if hq else UPLOAD_MAX)
            if src: return src
        except PlatformAccessError: raise
        except RuntimeError as e: logging.warning("Full download failed: %s",str(e)[:160])
    raise RuntimeError("Полный файл не получен.")
def section_starts(meta,dur):
    # Choose one moment per separated zone. Never use opening/closing chapters as a fallback.
    slots=studio.middle_slots(dur,30,5)
    ranked=[]
    for point in meta.get("heatmap") or []:
        try:
            start=(float(point["start_time"])+float(point["end_time"]))/2-15
            score=float(point["value"])
            if math.isfinite(start) and math.isfinite(score): ranked.append((start,score))
        except (KeyError,ValueError,TypeError): continue
    chosen=[]
    for lo,center,hi in slots:
        options=[(score,-abs(start-center),start) for start,score in ranked if lo<=start<=hi]
        if options: start=max(options)[2]
        else:
            chapters=[]
            for chapter in meta.get("chapters") or []:
                try:
                    start=float(chapter["start_time"])
                    if lo<=start<=hi: chapters.append(start)
                except (KeyError,ValueError,TypeError): continue
            start=min(chapters,key=lambda x:abs(x-center)) if chapters else center
        chosen.append(round(start,3))
    return chosen
def download_section(url,folder,start,duration,express=False):
    end=min(duration,start+31)
    for fmt in (source_formats(True) if express else source_formats(False)[:2]):
        try:
            src=download_attempt(url,folder,fmt,(start,end),express=express,max_bytes=LARGE_UPLOAD_MAX if express else UPLOAD_MAX)
            if src:
                actual,_,_,_=probe(src)
                # Refuse a whole-file response or truncated clip: the section engine must actually return a range.
                if 29.5<=actual<=34: return src
                logging.warning("Section length invalid: %.2f",actual)
        except PlatformAccessError: raise
        except RuntimeError as e: logging.warning("Section download failed: %s",str(e)[:160])
    raise RuntimeError("Площадка не отдала запрошенный фрагмент. Загрузи исходник через браузер.")

def even(dur):
    if dur<30: raise RuntimeError("Для 30-секундных клипов исходник должен быть не короче 30 секунд.")
    return [round((dur-30)*i/4,3) for i in range(5)]
def smart(src,dur,audio):
    # Analyze actual visual change and audio in each middle zone, including silent videos.
    profile=dict(studio.DEFAULT,count=5,length=30,viral=True,score=False)
    return [start for start,_ in studio.choose(__import__(__name__),src,dur,audio,profile)]
def timestamp(start):
    sec=max(0,int(start)); h,sec=divmod(sec,3600); m,sec=divmod(sec,60)
    return f"{h:02d}:{m:02d}:{sec:02d}"
def tc(ms):
    h,ms=divmod(max(0,int(ms)),3600000); m,ms=divmod(ms,60000); s,ms=divmod(ms,1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
def subs(src,start,folder,audio,length=30):
    if not audio: return None
    wav=folder/"speech.wav"
    ff("-ss",start,"-i",src,"-t",length,"-vn","-ar","16000","-ac","1","-c:a","pcm_s16le",wav,timeout=120)
    out=folder/"recognized"
    run(["whisper-cli","-m","/opt/whisper/ggml-tiny.bin","-f",str(wav),"-l","auto","-t","1","-oj","-of",str(out),"-np"],600)
    doc=json.loads((folder/"recognized.json").read_text())
    lang=doc.get("result",{}).get("language","ru"); rows=[]
    for item in doc.get("transcription",[]):
        text=" ".join(item.get("text","").split()).strip(); off=item.get("offsets",{})
        if not text or not off or re.fullmatch(r"\[.*\]|\(.*\)",text): continue
        if lang not in ("ru","russian"):
            try:
                from deep_translator import GoogleTranslator
                text=GoogleTranslator(source="auto",target="ru").translate(text)
            except Exception: raise RuntimeError("Перевод субтитров недоступен. Попробуй русскоязычный исходник.")
        if text:
            import textwrap
            rows.append((off["from"],min(off["to"],int(length*1000)),"\n".join(textwrap.wrap(text,32))))
    if not rows: return None
    srt=folder/"subs.srt"
    srt.write_text("\n\n".join(f"{i}\n{tc(a)} --> {tc(b)}\n{txt}" for i,(a,b,txt) in enumerate(rows,1)),encoding="utf-8")
    return srt
def clip(src,start,out,srt,hq=False):
    # Normalize non-square pixels first, then center-crop a true 9:16 frame.
    vf="scale=w='max(2,trunc(iw*sar/2)*2)':h=ih:flags=fast_bilinear,setsar=1,crop=w='max(2,trunc(min(iw,ih*9/16)/2)*2)':h='max(2,trunc(min(ih,iw*16/9)/2)*2)':x='(iw-ow)/2':y='(ih-oh)/2',fps=30,scale=1080:1920:flags=fast_bilinear,setsar=1"
    if hq: vf=vf.replace("flags=fast_bilinear","flags=lanczos")
    if srt: vf+=",subtitles="+str(srt)+":force_style='FontName=DejaVu Sans,FontSize=17,PrimaryColour=&H00FFFFFF,OutlineColour=&H00101010,BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV=30,Bold=1'"
    encoding=["-preset","veryfast","-crf","18","-maxrate","12M","-bufsize","24M","-profile:v","high","-b:a","192k"] if hq else ["-preset","ultrafast","-tune","zerolatency","-b:v","1800k","-maxrate","2200k","-bufsize","4400k","-b:a","96k"]
    ff("-ss",start,"-i",src,"-t","30","-map","0:v:0","-map","0:a:0?","-vf",vf,"-c:v","libx264","-threads","1","-pix_fmt","yuv420p","-c:a","aac",*encoding,"-movflags","+faststart",out)
def transfer_result(chat,path,caption):
    if not PUBLIC: raise RuntimeError("Результат больше лимита Telegram.")
    key=secrets.token_urlsafe(24); dst=RESULT_DIR/(key+".mp4")
    with lock:
        for k,(p,exp) in list(results.items()):
            if exp<time.time(): results.pop(k,None); p.unlink(missing_ok=True)
        if len(results)>=10: raise RuntimeError("Хранилище результатов заполнено.")
        shutil.move(str(path),dst); results[key]=(dst,time.time()+3600)
    try: send(chat,caption+"\n📥 Скачать MP4 без дополнительного сжатия. Ссылка действует 1 час.",{"inline_keyboard":[[{"text":"⬇️ Скачать видео","url":PUBLIC+"/result/"+key}]]})
    except Exception:
        with lock: results.pop(key,None)
        dst.unlink(missing_ok=True); raise
    return key
@app.get("/result/<key>")
def result_page(key):
    with lock: item=results.get(key)
    if not item or item[1]<time.time(): abort(410)
    return send_file(item[0],as_attachment=True,download_name="clip-studio.mp4",max_age=0)
def sendvideo(chat,path,caption):
    if path.stat().st_size>49*1024*1024: transfer_result(chat,path,caption); return
    with open(path,"rb") as f:
        try:
            enc=MultipartEncoder(fields={"chat_id":str(chat),"caption":caption,"supports_streaming":"true","video":(path.name,f,"video/mp4")})
            response=requests.post(BASE+"/sendVideo",data=enc,headers={"Content-Type":enc.content_type},timeout=(15,240)).json()
            if response.get("ok"): return
        except Exception: pass
    transfer_result(chat,path,caption)
def video_spec(src):
    doc=json.loads(run(["ffprobe","-v","error","-show_streams","-of","json",str(src)],60))
    v=next(x for x in doc["streams"] if x.get("codec_type")=="video" and not x.get("disposition",{}).get("attached_pic"))
    w,h=int(v["width"]),int(v["height"])
    rotation=next((x.get("rotation",0) for x in v.get("side_data_list",[]) if "rotation" in x),0)
    if abs(int(rotation))%180==90: w,h=h,w
    from fractions import Fraction
    try: fps=Fraction(v.get("avg_frame_rate","30/1"))
    except (ValueError,ZeroDivisionError): fps=Fraction(30)
    if fps<=0 or fps>120: fps=Fraction(30)
    sar=v.get("sample_aspect_ratio","1:1").replace(":","/")
    if not re.fullmatch(r"[1-9]\d*/[1-9]\d*",sar): sar="1/1"
    if abs(int(rotation))%180==90: sar="/".join(sar.split("/")[::-1])
    return w,h,str(fps),sar
def encoding(w,h):
    return ["-c:v","libx264","-threads","1","-preset","veryfast","-crf","17","-pix_fmt","yuv420p" if w%2==0 and h%2==0 else "yuv444p","-c:a","aac","-b:a","192k","-ar","48000","-ac","2"]
def normalize(src,start,length,out,w,h,audio,fps,sar):
    args=["-ss",str(start),"-i",str(src)]
    if not audio: args+=["-f","lavfi","-i","anullsrc=r=48000:cl=stereo"]
    args+=["-t",str(length),"-map","0:v:0","-map","0:a:0" if audio else "1:a:0","-vf",f"setsar={sar},fps={fps}","-af","apad",*encoding(w,h),str(out)]
    ff(*args,timeout=1800)
def insert(chat,src,ad,folder,position=50,scale=68,anchor="center"):
    dur,audio,_,_=probe(src); ad_d,ad_a,_,_=probe(ad)
    w,h,fps,sar=video_spec(src)
    if dur<0.2: raise RuntimeError("Слишком короткое видео.")
    mid=dur*max(10,min(90,position))/100
    normalize(src,0,mid,folder/"first.mp4",w,h,audio,fps,sar)
    normalize(src,mid,dur-mid,folder/"last.mp4",w,h,audio,fps,sar)
    frame=folder/"freeze.png"
    ff("-ss",mid,"-i",src,"-frames:v","1","-an",frame,timeout=120)
    ow=max(2,int(w*scale/100)//2*2); oh=max(2,int(h*scale/100)//2*2)
    args=["-loop","1","-framerate",fps,"-i",str(frame),"-i",str(ad)]
    if not ad_a: args+=["-f","lavfi","-i","anullsrc=r=48000:cl=stereo"]
    xy={"center":"(W-w)/2:(H-h)/2","top":"(W-w)/2:0","bottom":"(W-w)/2:H-h","left":"0:(H-h)/2","right":"W-w:(H-h)/2"}.get(anchor,"(W-w)/2:(H-h)/2")
    filt=f"[0:v]setsar={sar},fps={fps}[bg];[1:v]scale={ow}:{oh}:force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1[ad];[bg][ad]overlay={xy}:format=auto[v]"
    args+=["-filter_complex",filt,"-map","[v]","-map","1:a:0" if ad_a else "2:a:0","-t",str(ad_d),"-af","apad",*encoding(w,h),str(folder/"ad.mp4")]
    ff(*args,timeout=1800)
    lst=folder/"concat.txt"; lst.write_text("file 'first.mp4'\nfile 'ad.mp4'\nfile 'last.mp4'\n")
    output=folder/"banner-result.mp4"
    ff("-f","concat","-safe","0","-i",lst,"-c","copy","-movflags","+faststart",output)
    final_w,final_h,_,_=video_spec(output)
    if (final_w,final_h)!=(w,h): raise RuntimeError("Контроль разрешения не пройден.")
    sendvideo(chat,output,f"✅ Реклама поверх основного кадра\n📐 {w}×{h} — исходное разрешение\n⏸ Пауза на {mid:.1f} с, реклама {ad_d:.1f} с.\n🎞 Высокое качество CRF 17. Оригинал продолжается после рекламы.")

def encode_one(chat,src,start,display_start,i,folder,audio):
    began=time.monotonic()
    send(chat,f"⚙️ Клип {i}/5 • тайм-код {int(display_start//60):02d}:{int(display_start%60):02d} • монтаж и субтитры…")
    sub=folder/f"clip{i}"; sub.mkdir()
    subtitle_error=False
    try: srt=subs(src,start,sub,audio)
    except Exception as e:
        logging.warning("Subtitle generation failed: %s",type(e).__name__); srt=None; subtitle_error=True
    output=sub/f"clip-{i:02d}.mp4"
    try: clip(src,start,output,srt)
    except RuntimeError:
        if not srt: raise
        logging.warning("Subtitle rendering failed; retrying clip without subtitles"); srt=None; subtitle_error=True; clip(src,start,output,None)
    status="⚠️ Субтитры не удалось создать" if subtitle_error else ("💬 Русские субтитры" if srt else "🔇 Речь не обнаружена — субтитры отсутствуют")
    logging.info("Clip %d encoded in %.2fs",i,time.monotonic()-began)
    return output,f"🎬 Клип {i}/5\n1080×1920 • 30 секунд\n{status}",sub
def deliver_one(chat,artifact):
    output,caption,sub=artifact
    began=time.monotonic()
    sendvideo(chat,output,caption)
    shutil.rmtree(sub)
    logging.info("Clip delivered in %.2fs",time.monotonic()-began)
def render_one(chat,src,start,display_start,i,folder,audio):
    deliver_one(chat,encode_one(chat,src,start,display_start,i,folder,audio))
def copy_clip(src,start,out):
    ff("-ss",start,"-i",src,"-t","30","-map","0:v:0","-map","0:a:0?","-c","copy","-avoid_negative_ts","make_zero","-movflags","+faststart",out,timeout=120)
    duration,_,w,h=probe(out)
    if not 27.5<=duration<=34:
        raise RuntimeError("У исходника слишком длинный интервал между ключевыми кадрами. Для точных 30 секунд используй обычную нарезку.")
    return duration,w,h
def encode_express(src,start,i,folder,audio):
    began=time.monotonic()
    sub=folder/f"clip{i}"; sub.mkdir()
    out=sub/f"clip-{i:02d}.mp4"
    subtitle_error=False
    try: srt=subs(src,start,sub,audio)
    except Exception as e:
        logging.warning("Express subtitle generation failed: %s",type(e).__name__)
        srt=None; subtitle_error=True
    try: clip(src,start,out,srt,hq=True)
    except RuntimeError:
        if not srt: raise
        logging.warning("Express subtitle rendering failed; retrying without subtitles")
        srt=None; subtitle_error=True
        clip(src,start,out,None,hq=True)
    dur,_,w,h=probe(out)
    if (w,h)!=(1080,1920): raise RuntimeError("Не удалось сформировать вертикальное видео.")
    status="⚠️ Субтитры не удалось создать" if subtitle_error else ("💬 Русские субтитры" if srt else "🔇 Речь не обнаружена — субтитры отсутствуют")
    logging.info("Express clip %d encoded in %.2fs; subtitles=%s",i,time.monotonic()-began,bool(srt))
    return out,f"⚡ Экспресс {i}/5\n1080×1920 • 9:16 • HQ • {dur:.1f} с\n{status}",sub
def render_batch(chat,src,starts,folder,audio,express=False):
    # Single encoder plus one network uploader. Keep memory and disk bounded.
    began=time.monotonic(); sent=0
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending=None
        for i,start in enumerate(starts,1):
            artifact=encode_express(src,start,i,folder,audio) if express else encode_one(chat,src,start,start,i,folder,audio)
            if express:
                output,caption,sub=artifact
                artifact=(output,caption+"\n⏱ Исходник: "+timestamp(start),sub)
            if pending is not None: pending.result(); sent+=1
            pending=pool.submit(deliver_one,chat,artifact)
        if pending is not None: pending.result(); sent+=1
    elapsed=time.monotonic()-began
    logging.info("Batch completed: mode=%s sent=%d elapsed=%.2fs","express" if express else "normal",sent,elapsed)
    send(chat,f"✨ Готово! Все пять клипов отправлены.\n⏱ Монтаж и отправка: {elapsed:.1f} с (без загрузки исходника).",menu())
def work(chat,mode,source,fid):
    with tempfile.TemporaryDirectory(prefix="clipstudio-") as tmp:
        folder=Path(tmp)
        if isinstance(source,dict):
            src=folder/"source.mp4"; shutil.move(source["path"],src)
        elif mode in ("ai","ai_express") and allowed(source):
            express=mode=="ai_express"
            began=time.monotonic()
            send(chat,"🌐 Проверяю ссылку и форматы видео…")
            full=folder/"full"; full.mkdir()
            try: meta,duration=video_metadata(source)
            except PlatformAccessError: raise
            except RuntimeError:
                send(chat,"🔄 Метаданные недоступны. Пробую обычную загрузку и проверку длительности файла.")
                src=download_url(source,full,hq=express)
                dur,audio,_,_=probe(src)
                render_batch(chat,src,smart(src,dur,audio),folder,audio,express=express); return
            # For long videos try the range engine first to avoid downloading gigabytes.
            src=None
            if duration<=600:
                try: src=download_url(source,full,hq=express)
                except PlatformAccessError: raise
                except RuntimeError: pass
            if src is None:
                send(chat,"✂️ Режим фрагментов: получаю только нужные участки видео. Выбираю пять разнесённых участков центральной части, учитывая популярность и главы, если площадка их сообщает.")
                starts=section_starts(meta,duration)
                part=folder/"section"; part.mkdir()
                sent=0
                try:
                    for i,start in enumerate(starts,1):
                        send(chat,f"📥 Фрагмент {i}/5 • исходный тайм-код {timestamp(start)}…")
                        segment=download_section(source,part,start,duration,express=express)
                        _,audio,_,_=probe(segment)
                        if express:
                            out,caption,sub=encode_express(segment,0,i,folder,audio)
                            deliver_one(chat,(out,caption+"\n⏱ Исходник: "+timestamp(start),sub))
                        else: render_one(chat,segment,0,start,i,folder,audio)
                        sent+=1
                except PlatformAccessError: raise
                except RuntimeError:
                    if sent: raise RuntimeError(f"Отправлено {sent} из 5 клипов. Остальные фрагменты недоступны. Загрузи исходник через браузер.")
                    send(chat,"🔄 Площадка не поддерживает частичную загрузку. Пробую полный файл.")
                    src=download_url(source,full,hq=express)
                if sent==5:
                    send(chat,f"✨ Готово! Все пять клипов отправлены.\n⏱ Загрузка фрагментов и обработка: {time.monotonic()-began:.1f} с.",menu()); return
        else: src=folder/"source.mp4"; download(source,src)
        dur,audio,_,_=probe(src)
        if mode=="banner":
            ad=folder/"banner.mp4"
            if Path("/app/banner.mp4").exists(): shutil.copyfile("/app/banner.mp4",ad)
            else: raise RuntimeError("Встроенный рекламный файл отсутствует в сборке.")
            send(chat,"🎦 Вставляю рекламу ровно посередине…"); insert(chat,src,ad,folder); return
        if mode in ("express","ai_express"):
            send(chat,"⚡ Видео получено. Обрезаю пять фрагментов до 1080×1920 и создаю субтитры…")
            starts=smart(src,dur,audio) if mode=="ai_express" else even(dur)
            render_batch(chat,src,starts,folder,audio,express=True); return
        send(chat,"🔎 Видео получено. Выбираю моменты и распознаю речь.")
        starts=smart(src,dur,audio) if mode=="ai" else even(dur)
        render_batch(chat,src,starts,folder,audio)

def worker():
    while True:
        chat,mode,src,fid=jobs.get()
        try:
            if mode in ("studio","studio_batch","banner_pro"): studio.process(__import__(__name__),chat,mode,src,fid)
            else: work(chat,mode,src,fid)
        except Exception as e:
            logging.warning("Job failed (%s): %s",mode,str(e)[:250] if isinstance(e,RuntimeError) else type(e).__name__)
            try:
                send(chat,"⚠️ "+(str(e) if isinstance(e,RuntimeError) else "Обработка не завершилась. Попробуй другой ролик."),back(mode))
            except Exception: pass
        finally:
            if isinstance(src,dict): Path(src["path"]).unlink(missing_ok=True)
            with lock: busy.discard(chat)
            jobs.task_done()
def submit(chat,mode,source,fid=None,notify=True,keep_on_failure=False):
    if mode in ("studio","studio_batch","banner_pro") and fid is None: fid=studio.snapshot(chat)
    accepted=False
    with lock:
        if chat in busy: result="⏳ Предыдущая задача ещё обрабатывается."
        else:
            try: jobs.put_nowait((chat,mode,source,fid)); busy.add(chat); accepted=True; result="✅ Задание принято. Бесплатный сервер обрабатывает один ролик за раз."
            except queue.Full: result="⏳ Очередь заполнена. Попробуй позже."
    if not accepted and isinstance(source,dict) and not keep_on_failure: Path(source["path"]).unlink(missing_ok=True)
    if notify: send(chat,result)
    return accepted
def upload_space_required(mode,total,offset=0):
    # Banner keeps normalized parts and a concatenated output alongside the input.
    # This is an estimate, not an upper bound on the encoded result.
    extra=2*total if mode in ("banner","banner_pro") else 512*1024*1024
    return max(0,total-offset)+extra+DISK_RESERVE
def upload_link(chat,mode):
    if not PUBLIC: send(chat,"Загрузка через браузер пока недоступна.",back(mode)); return
    if mode in ("banner","banner_pro") and not Path("/app/banner.mp4").exists():
        send(chat,"Встроенный рекламный файл отсутствует.",back(mode)); return
    with lock: cleanup_uploads()
    ticket=make_upload_ticket(chat,mode)
    send(chat,f"📤 Персональная ссылка действительна {24 if mode in LARGE_UPLOAD_MODES else 2} часа и сохраняет силу после перезапуска приложения. Выбери видео до {upload_gb(mode)} ГБ. Длительность до 2 часов. Перед загрузкой проверяется свободное место. Результат придёт в этот чат. Не пересылай ссылку другим.",{"inline_keyboard":[[{"text":"Открыть загрузчик видео","url":PUBLIC+"/upload/"+ticket}],[{"text":"🏠 Главное меню","callback_data":"home"}]]})

@app.route("/upload/<ticket>",methods=["GET","POST"],strict_slashes=False)
def browser_upload(ticket):
    data=read_upload_ticket(ticket)
    if not data: return "Ссылка недействительна или истекла. Открой новую в Telegram.",410
    chat,mode,expires=data
    limit=upload_limit(mode)
    if request.method=="GET":
        html="""<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>CLIP STUDIO — Upload</title><style>body{background:#06140b;color:#f5fff7;font:16px system-ui;margin:0;padding:24px}main{max-width:480px;margin:6vh auto;background:#122c1d;border-radius:22px;padding:24px}h1{color:#69ff9b}input,button,progress{width:100%;margin:12px 0}button{background:#34c76b;color:#07170d;border:0;border-radius:12px;padding:14px;font-weight:700}small{color:#b4d7bf}</style><main><h1>🎬 NEOPY CLIP STUDIO 3.2</h1><p>Загрузить исходное видео</p><small>До __LIMIT_GB__ ГБ и 2 часов. Загрузка частями, без изменения качества исходника. Используй видео, на обработку которых имеешь права.</small><input type="file" id="f" accept="video/*,.mp4,.mov,.mkv,.webm"><button id="b">Загрузить и обработать</button><progress id="p" max="100" value="0"></progress><p id="s" role="status" aria-live="polite">Выбери видео, затем нажми кнопку.</p><small>Если файл находится в iCloud, сначала дождись его загрузки на телефон. При проблемах открой страницу в Safari или Chrome. Не закрывай страницу во время передачи.</small></main><script>
const f=document.getElementById('f'),b=document.getElementById('b'),p=document.getElementById('p'),s=document.getElementById('s'),MAX=__LIMIT_BYTES__;
const uploadPath=location.pathname.replace(/\/+$/,'');
const wait=ms=>new Promise(r=>setTimeout(r,ms));
function http(method,path,body,onprogress){
  return new Promise((resolve,reject)=>{
    const x=new XMLHttpRequest();x.open(method,path,true);x.timeout=120000;
    if(method==='POST')x.setRequestHeader('Content-Type','application/octet-stream');
    if(onprogress)x.upload.onprogress=onprogress;
    x.onload=()=>{
      if(x.status>=200&&x.status<300){try{resolve(JSON.parse(x.responseText))}catch(e){reject(Error('Некорректный ответ сервера.'))}return}
      const err=Error(x.status===410||x.status===404?'Ссылка недействительна или истекла.':(x.responseText.length<300?x.responseText:'Ошибка сервера HTTP '+x.status));
      err.code=x.status;err.fatal=[400,404,410,413].includes(x.status);reject(err);
    };
    x.onerror=()=>reject(Error('Соединение прервано. Проверь интернет.'));
    x.ontimeout=()=>reject(Error('Сервер не ответил. Повторяю передачу.'));
    x.onabort=()=>reject(Error('Передача прервана.'));
    x.send(body||null);
  });
}
function state(){return http('GET',uploadPath+'/status?t='+Date.now(),null)}
function progress(n,total){p.value=Math.min(100,n/total*100);s.textContent='Загрузка: '+p.value.toFixed(1)+'% • '+(n/1048576).toFixed(1)+' / '+(total/1048576).toFixed(1)+' МБ'}
f.onchange=()=>{const v=f.files[0];p.value=0;s.textContent=v?'Выбрано '+(v.size/1048576).toFixed(1)+' МБ. Нажми «Загрузить и обработать».':'Выбери видео.'};
b.onclick=async()=>{
  const v=f.files[0];if(!v||v.size<1||v.size>MAX){s.textContent='Выбери видео до __LIMIT_GB__ ГБ.';return}
  b.disabled=true;f.disabled=true;s.textContent='Подключаюсь к серверу…';
  let completed=false;
  try{
    let st=await state(),offset=st.offset,failures=0;
    let chunk=Math.min(st.chunk_size||1048576,1048576);
    if(!st.complete){s.textContent="Проверяю место на сервере…";await http("POST",uploadPath+"?preflight=1&total="+v.size,null)}
    if(st.total&&st.total!==v.size)throw Error('Размер выбранного файла отличается. Выбери прежний файл или открой новую ссылку.');
    while(!st.complete){
      try{
        if(offset>=v.size){
          s.textContent='Файл передан. Ставлю видео в очередь…';
          st=await http('POST',uploadPath+'?finish=1',null);
        }else{
          const end=Math.min(offset+chunk,v.size),base=offset;
          progress(offset,v.size);
          st=await http('POST',uploadPath+'?offset='+offset+'&total='+v.size+'&length='+(end-offset),v.slice(offset,end),e=>progress(base+Math.min(e.loaded,end-base),v.size));
        }
        offset=st.offset;failures=0;
      }catch(e){
        if(e.code===413&&chunk>262144){chunk=Math.max(262144,Math.floor(chunk/2));e.fatal=false}
        if(e.fatal||++failures>6)throw e;
        s.textContent=e.message+' Повтор '+failures+'/6…';await wait(Math.min(10000,1000*failures));
        st=await state();
        if(st.total&&st.total!==v.size)throw Error('Размер файла изменился. Открой новую ссылку.');
        offset=st.offset;
      }
    }
    completed=true;p.value=100;s.textContent='✅ Видео принято сервером. Результат придёт в Telegram.';
  }catch(e){s.textContent=e.message+' Если ссылка действует, нажми кнопку ещё раз для продолжения.'}
  finally{if(!completed){b.disabled=false;f.disabled=false}}
};
</script></html>"""
        html=html.replace("__LIMIT_GB__",str(upload_gb(mode))).replace("__LIMIT_BYTES__",str(limit))
        return Response(html,mimetype="text/html",headers={"Cache-Control":"no-store","Referrer-Policy":"no-referrer","X-Content-Type-Options":"nosniff","X-Frame-Options":"DENY"})
    # Set this before accessing the request body, while keeping the webhook limit unchanged.
    request.max_content_length=CHUNK_MAX
    if request.args.get("preflight")=="1":
        try: total=int(request.args.get("total","0"))
        except ValueError: return "Неверный размер.",400
        if not 0<total<=limit: return f"Лимит {upload_gb(mode)} ГБ.",413
        with lock:
            st=partial_uploads.get(ticket)
            offset=st["offset"] if st else 0
        required=upload_space_required(mode,total,offset)
        free=shutil.disk_usage(tempfile.gettempdir()).free
        if free<required: return f"Недостаточно места: нужно {required/1024**3:.1f} ГБ, доступно {free/1024**3:.1f} ГБ. Уменьши файл или увеличь диск сервера.",507
        return {"ok":True,"free":free,"required":required}
    finishing=request.args.get("finish")=="1"
    if not finishing:
        try:
            offset=int(request.args.get("offset","-1")); total=int(request.args.get("total","0"))
            length=int(request.args.get("length",str(request.content_length or 0)))
        except ValueError: return "Неверные параметры загрузки.",400
        if request.content_length is not None and request.content_length!=length: return "Размер блока не совпадает.",400
        if not 0<total<=limit or not 0<length<=CHUNK_MAX or offset<0 or offset+length>total: return f"Некорректный размер. Максимум {upload_gb(mode)} ГБ, блок до 8 МБ.",413
    if not upload_slots.acquire(blocking=False): return "Другой блок загружается.",429
    try:
        chat,mode,expires=data
        with lock:
            st=partial_uploads.get(ticket)
            if st and st.get("complete"): return {"offset":st["total"],"total":st["total"],"complete":True}
            if finishing and (not st or st["offset"]!=st["total"]): return "Файл ещё не загружен полностью.",409
            if chat in busy: return "Предыдущая задача активна.",409
        if finishing: return finalize_upload(ticket,st,chat,mode)
        with lock:
            if st is None:
                if offset!=0: return "Сервер перезапустился; загрузка продолжится с начала.",409
                if len(partial_uploads)>=100: return "Слишком много активных загрузок.",429
                if shutil.disk_usage(tempfile.gettempdir()).free<upload_space_required(mode,total,0): return "Недостаточно места на сервере для исходника и обработки.",507
                fd,path=tempfile.mkstemp(prefix="clip-upload-",suffix=".mp4"); os.close(fd)
                st={"path":path,"total":total,"offset":0,"complete":False,"expires":expires}; partial_uploads[ticket]=st
            if total!=st["total"]: return "Размер файла изменился.",409
            current=st["offset"]
        if offset<current and offset+length<=current:
            if current==total: return finalize_upload(ticket,st,chat,mode)
            return {"offset":current,"total":total,"complete":False}
        if offset!=current: return "Неверная позиция блока. Повтори загрузку.",409
        if shutil.disk_usage(tempfile.gettempdir()).free<upload_space_required(mode,total,current): return "На сервере недостаточно места для завершения загрузки и обработки.",507
        received=0
        with open(st["path"],"r+b") as file:
            file.seek(current)
            try:
                while received<length:
                    block=request.stream.read(min(65536,length-received))
                    if not block: break
                    file.write(block); received+=len(block)
                if received!=length:
                    file.truncate(current); logging.warning("Upload chunk incomplete: received=%d expected=%d",received,length); return "Блок загружен не полностью.",503
            except Exception:
                file.truncate(current); raise
        with lock: st["offset"]=current+received
        if current==0: logging.info("Browser upload started: mode=%s bytes=%d",mode,total)
        if st["offset"]<total: return {"offset":st["offset"],"total":total,"complete":False}
        return finalize_upload(ticket,st,chat,mode)
    finally: upload_slots.release()
def finalize_upload(ticket,st,chat,mode):
    # No ffprobe or Telegram network call in the upload request. The worker validates the source.
    payload=UPLOAD_SIGNER.loads(ticket,max_age=LARGE_UPLOAD_TTL)
    profile=None
    if mode in ("studio","banner_pro") and "p" in payload:
        profile=miniapp.job_profile(chat,payload["p"])
    if not submit(chat,mode,{"path":st["path"]},profile,notify=False,keep_on_failure=True):
        return "Очередь занята. Файл сохранён; повтори подтверждение.",429
    with lock: st["complete"]=True
    logging.info("Browser upload queued: mode=%s bytes=%d",mode,st["total"])
    return {"offset":st["total"],"total":st["total"],"complete":True}
@app.get("/upload/<ticket>/status",strict_slashes=False)
def upload_status(ticket):
    data=read_upload_ticket(ticket)
    if not data: abort(410)
    mode=data[1]
    with lock:
        st=partial_uploads.get(ticket)
        if not st: return {"offset":0,"total":0,"complete":False,"chunk_size":CHUNK_DEFAULT,"max_bytes":upload_limit(mode)}
        return {"offset":st["offset"],"total":st["total"],"complete":st["complete"],"chunk_size":CHUNK_DEFAULT,"max_bytes":upload_limit(mode)}

def handle(u):
    cb=u.get("callback_query")
    if cb:
        chat=cb.get("message",{}).get("chat",{}).get("id")
        if not chat: return
        api("answerCallbackQuery",{"callback_query_id":cb["id"]}); mode=cb.get("data","home")
        if mode.startswith("upload_") and mode[7:] in UPLOAD_MODES: upload_link(chat,mode[7:]); return
        if studio.callback(__import__(__name__),chat,mode): return
        if mode=="setbanner": modes[chat]="banner"; show(chat,"banner")
        elif mode=="ai_express":
            modes[chat]=mode; send(chat,"⚡ ИИ ЭКСПРЕСС\n\nПришли ссылку на доступное видео с YouTube, VK Видео, Rutube или другой поддерживаемой площадки. Выбираю пять разнесённых моментов из центральной части видео. Для длинных ссылок использую популярность и главы при наличии; для файла — движение и звук. Пять фрагментов по 30 секунд, вертикальная обрезка 1080×1920 (9:16), улучшенное качество HQ, автоматические русские субтитры при наличии речи. Для лучшей детализации выбирается доступный источник высокого разрешения. Время скачивания зависит от площадки.",back(mode))
        elif mode=="express":
            modes[chat]=mode; send(chat,"⚡ ЭКСПРЕСС\n\n5 фрагментов по 30 секунд. Вертикальная обрезка 1080×1920 (9:16) без растягивания. Автоматические русские субтитры при наличии речи. Для максимальной скорости отправь MP4 с H.264/AAC. Время передачи файла и серверная нагрузка могут увеличить обработку.",back("express"))
        elif mode in SCREENS: modes[chat]=mode; show(chat,mode)
        return
    m=u.get("message")
    if not m or m.get("chat",{}).get("type")!="private": return
    chat=m["chat"]["id"]; text=(m.get("text") or "").strip()
    if text.startswith("/start") or text=="/menu": modes[chat]="home"; show(chat,"home"); return
    if text=="/setbanner": modes[chat]="banner"; show(chat,"banner"); return
    if text=="/mini":
        send(chat,"📱 NEOPY Mini App",{"inline_keyboard":[[{"text":"Открыть видеоредактор","web_app":{"url":PUBLIC+"/mini"}}]]} if PUBLIC.startswith("https://") else menu()); return
    if text=="/studio": studio.show(__import__(__name__),chat); return
    if text=="/help": send(chat,"/start — меню\n\nВидео до 20 МБ — Баннер или Нарезка. Ссылки — ИИ нарезка.",menu()); return
    mode=modes.get(chat,"home")
    if studio.message(__import__(__name__),chat,mode,m,text): return
    video=m.get("video") or m.get("document")
    if video:
        mime=video.get("mime_type","")
        if m.get("document") and mime and not mime.startswith("video/") and not str(video.get("file_name","")).lower().endswith(".mp4"): send(chat,"Пришли MP4."); return
        if video.get("file_size",0)>MAX:
            if mode in ("ai","cut","banner","express","ai_express"): upload_link(chat,mode)
            else: send(chat,"Выбери раздел и загрузку большого файла.",menu())
            return
        if mode=="banner" or mode=="setbanner": submit(chat,"banner",video["file_id"])
        elif mode in ("ai","cut","express","ai_express"): submit(chat,mode,video["file_id"])
        else: send(chat,"Выбери «Нарезка» или «Баннер».",menu())
    elif text and mode in ("ai","ai_express"):
        match=re.search(r"https?://[^\s<>]+",text)
        url=match.group(0).rstrip(".,!)]") if match else text
        if allowed(url): submit(chat,mode,url)
        else: send(chat,"🔗 Отправь ссылку на поддерживаемую площадку.",back(mode))
    else: send(chat,"Выбери инструмент в меню.",menu())
def update_worker():
    while True:
        u=updates.get()
        try: handle(u)
        except Exception as e: logging.warning("Update failed: %s",type(e).__name__)
        finally: updates.task_done()
@app.get("/")
@app.get("/healthz")
def health(): return {"status":"ok","version":VERSION,"telegram_configured":bool(TOKEN),"banner_ready":Path("/app/banner.mp4").exists(),"upload_max_bytes":UPLOAD_MAX,"large_upload_max_bytes":LARGE_UPLOAD_MAX,"upload_limits":{m:upload_limit(m) for m in UPLOAD_MODES},"queue":jobs.qsize()}
@app.post("/telegram")
def webhook():
    if not TOKEN: abort(503)
    if not hmac.compare_digest(request.headers.get("X-Telegram-Bot-Api-Secret-Token",""),SECRET): abort(403)
    u=request.get_json(silent=True)
    if not isinstance(u,dict): abort(400)
    uid=u.get("update_id")
    with lock:
        if uid in seen: return "OK"
        try: updates.put_nowait(u)
        except queue.Full: return "busy",503
        seen.add(uid); order.append(uid)
        if len(order)>512: seen.discard(order.popleft())
    return "OK"
def register():
    if not PUBLIC: logging.error("Missing RENDER_EXTERNAL_URL"); return
    for _ in range(6):
        try:
            api("setMyCommands",{"commands":json.dumps([{"command":"start","description":"Главное меню"},{"command":"menu","description":"Инструменты и Studio PRO"},{"command":"help","description":"Помощь"},{"command":"studio","description":"Studio PRO"},{"command":"mini","description":"Открыть Mini App"}],ensure_ascii=False)})
            api("setWebhook",{"url":PUBLIC+"/telegram","secret_token":SECRET,"allowed_updates":json.dumps(["message","callback_query"]),"max_connections":"2"})
            logging.info("Telegram webhook registered")
            if PUBLIC.startswith("https://"):
                try:
                    api("setChatMenuButton",{"menu_button":json.dumps({"type":"web_app","text":"NEOPY Studio","web_app":{"url":PUBLIC+"/mini"}},ensure_ascii=False)})
                    logging.info("Telegram Mini App menu registered")
                except RuntimeError as e: logging.warning("Mini App menu registration failed: %s",str(e)[:120])
            return
        except Exception as e: logging.warning("Webhook setup failed: %s",type(e).__name__); time.sleep(10)
    logging.error("Unable to register webhook")
miniapp.mount(__import__(__name__))
threading.Thread(target=update_worker,daemon=True).start()
threading.Thread(target=worker,daemon=True).start()
if TOKEN: threading.Thread(target=register,daemon=True).start()
else: logging.warning("BOT_TOKEN is not configured; Telegram integration disabled.")

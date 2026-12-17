"""NEOPY Studio PRO: bounded local media tools; no paid AI or persistent cloud implied."""
import os, time, math, re, json, shutil, tempfile, subprocess, threading, wave, logging
from pathlib import Path
from io import BytesIO
from array import array
from PIL import Image, ImageFilter, ImageStat

DEFAULT={"count":5,"length":30,"format":"9:16","focus":False,"viral":True,"subtitles":True,"style":"classic","upscale":False,"color":"off","clean":False,"dub":False,"music":False,"cover":False,"description":False,"silence":False,"stabilize":False,"smooth":False,"split":False,"score":False,"cloud":False,"position":50,"size":68,"anchor":"center"}
FORMATS={"9:16":(1080,1920),"16:9":(1920,1080),"1:1":(1080,1080),"4:5":(1080,1350)}
OPTIONS={
 "count":(1,3,5,7,10),"length":(15,30,60),"format":tuple(FORMATS),
 "focus":(False,True),"viral":(False,True),"subtitles":(False,True),"style":("classic","green","yellow","large"),
 "upscale":(False,True),"color":("off","cinema","warm","vivid"),"clean":(False,True),"dub":(False,True),"music":(False,True),
 "cover":(False,True),"description":(False,True),"silence":(False,True),"stabilize":(False,True),"smooth":(False,True),
 "split":(False,True),"score":(False,True),"cloud":(False,True),"position":(25,50,75),"size":(35,50,68,85),"anchor":("center","top","bottom","left","right")}
LABELS={"count":"Количество клипов","length":"Длительность, сек","format":"Формат кадра","focus":"Smart Focus · лица","viral":"Viral Moments · эвристика","subtitles":"Русские субтитры","style":"Стиль субтитров","upscale":"Upscale · резкость","color":"Color Studio","clean":"Voice Cleaner","dub":"Озвучка RU · синтез","music":"Music Studio","cover":"Обложка из кадров","description":"Название и теги","silence":"Удаление пауз","stabilize":"Стабилизация","smooth":"60 FPS · интерполяция","split":"Split Screen","score":"Viral Score · оценка","cloud":"Cloud · 1 час","position":"Позиция рекламы, %","size":"Размер рекламы, %","anchor":"Расположение рекламы"}
profiles={}; assets={}; batches={}; history={}; guard=threading.RLock()
ASSET_DIR=Path("/tmp/neopy-studio-assets"); ASSET_DIR.mkdir(exist_ok=True)
def snapshot(chat):
    with guard:
        p=dict(DEFAULT,**profiles.get(chat,{}))
        for kind in ("music","split"):
            item=assets.get((chat,kind))
            p[kind+"_path"]=str(item[0]) if item and item[1]>time.time() and item[0].exists() else None
        return p
def val(v):
    if isinstance(v,bool): return "ВКЛ" if v else "ВЫКЛ"
    return str(v)
def key(text,data): return {"text":text,"callback_data":data}
def show(a,chat,page=0):
    a.modes[chat]="studio"
    p=snapshot(chat)
    sections=[("🎬 Монтаж",("count","length","format","focus","viral","upscale","color","stabilize","smooth")),("💬 Звук и субтитры",("subtitles","style","clean","dub","music","silence","split")),("📊 Публикация",("cover","description","score","cloud"))]
    title,keys=sections[page]
    rows=[[key(LABELS[k]+": "+val(p[k]),"st_"+str(page)+"_"+k)] for k in keys]
    if page==1: rows += [[key("📥 Загрузить музыку","studio_asset_music")],[key("📥 Второе видео","studio_asset_split")]]
    rows += [[key("🎬 Монтаж","studio_page_0"),key("🎙 Звук","studio_page_1"),key("📊 Публикация","studio_page_2")],[key("📤 Загрузить большой файл","upload_studio")],[key("📦 Batch Studio","studio_batch"),key("🎦 Banner PRO","studio_banner")],[key("📂 Cloud","studio_history"),key("Сброс","studio_reset")],[key("🏠 Главное меню","home")]]
    a.send(chat,"💎 NEOPY STUDIO PRO • "+title+"\nНастрой параметры, затем отправь видео или ссылку. Локальные алгоритмы; тяжёлые фильтры могут работать медленно. Названия и Viral Score — эвристики, не прогноз просмотров.",{"inline_keyboard":rows})
def banner_menu(a,chat):
    a.modes[chat]="banner_pro"; p=snapshot(chat)
    rows=[[key(LABELS[k]+": "+val(p[k]),"st_b_"+k)] for k in ("position","size","anchor")]
    rows += [[key("📤 Файл до 20 ГБ","upload_banner_pro")],[key("💎 Studio PRO","studio_menu"),key("🏠 Меню","home")]]
    a.send(chat,"🎦 BANNER PRO\nНастрой момент, размер и положение встроенной рекламы. Затем отправь основное видео. Исходное разрешение сохраняется.",{"inline_keyboard":rows})
def callback(a,chat,data):
    if data=="studio_menu": show(a,chat); return True
    if data.startswith("studio_page_") and data[-1:] in ("0","1","2"): show(a,chat,int(data[-1])); return True
    if data=="studio_banner": banner_menu(a,chat); return True
    if data.startswith("st_"):
        _,page,k=data.split("_",2)
        if k not in OPTIONS or page not in ("0","1","2","b"): return True
        if page=="b" and k not in ("position","size","anchor"): return True
        with guard:
            p=profiles.setdefault(chat,{})
            values=OPTIONS[k]; p[k]=values[(values.index(p.get(k,DEFAULT[k]))+1)%len(values)]
        if page=="b": banner_menu(a,chat)
        else: show(a,chat,int(page))
        return True
    if data=="studio_reset":
        with guard: profiles.pop(chat,None)
        show(a,chat); return True
    if data in ("studio_asset_music","studio_asset_split"):
        a.modes[chat]=data; a.send(chat,"Пришли свой аудиофайл или второе видео до 20 МБ. Хранение временное, до 2 часов.",{"inline_keyboard":[[key("Отмена","studio_page_1")]]}); return True
    if data=="studio_batch":
        a.modes[chat]="studio_batch"
        with guard: batches[chat]=[]
        a.send(chat,"📦 BATCH STUDIO\nОтправь до 3 видеофайлов или ссылок по одному. Затем нажми «Начать». Используются текущие настройки Studio PRO.",{"inline_keyboard":[[key("Начать","studio_batch_run")],[key("Отмена","studio_menu")]]}); return True
    if data=="studio_batch_run":
        with guard: sources=list(batches.get(chat,[]))
        if not sources: a.send(chat,"Сначала добавь видео."); return True
        if a.submit(chat,"studio_batch",sources):
            with guard: batches.pop(chat,None)
            a.modes[chat]="studio"
        return True
    if data=="studio_history":
        with guard: items=list(history.get(chat,[]))
        with a.lock: live={k for k,(p,exp) in a.results.items() if exp>time.time() and p.exists()}
        items=[(k,title) for k,title in items if k in live]
        with guard: history[chat]=items
        rows=[[{"text":title[:60],"url":a.PUBLIC+"/result/"+k}] for k,title in items[-10:]]
        rows.append([key("🏠 Главное меню","home")])
        a.send(chat,"📂 NEOPY Cloud\nВременные личные ссылки (1 час). После перезапуска бесплатного сервера файлы могут исчезнуть." if items else "📂 NEOPY Cloud\nНет доступных файлов. Включи Cloud в Studio PRO → Публикация.",{"inline_keyboard":rows}); return True
    return False
def message(a,chat,mode,m,text):
    if mode not in ("studio","banner_pro","studio_batch","studio_asset_music","studio_asset_split"): return False
    if mode.startswith("studio_asset_"):
        kind=mode.rsplit("_",1)[-1]
        file=m.get("audio") or m.get("voice") or m.get("video") or m.get("document")
        if not file or file.get("file_size",0)>a.MAX: a.send(chat,"Нужен медиафайл до 20 МБ."); return True
        fd,name=tempfile.mkstemp(prefix=kind+"-",dir=ASSET_DIR); os.close(fd); path=Path(name)
        try:
            a.download(file["file_id"],path)
            doc=json.loads(a.run(["ffprobe","-v","error","-show_streams","-of","json",str(path)],60))
            required="audio" if kind=="music" else "video"
            if not any(x.get("codec_type")==required for x in doc["streams"]): raise RuntimeError("Неподходящий тип файла.")
            with guard:
                now=time.time()
                for k,(old,exp) in list(assets.items()):
                    if exp<=now: old.unlink(missing_ok=True); assets.pop(k,None)
                if len(assets)>=30 and (chat,kind) not in assets: raise RuntimeError("Временное хранилище заполнено.")
                old=assets.get((chat,kind))
                if old: old[0].unlink(missing_ok=True)
                assets[(chat,kind)]=(path,now+7200); profiles.setdefault(chat,{})[kind]=True
            a.send(chat,"✅ Файл принят. Эффект включён."); show(a,chat,1)
        except Exception as e:
            path.unlink(missing_ok=True); a.send(chat,"Не удалось принять файл: "+str(e)[:150])
        return True
    video=m.get("video") or m.get("document"); source=None
    if video:
        if video.get("file_size",0)>a.MAX:
            if mode=="studio_batch": a.send(chat,"В пакетном режиме используй ссылки или файлы до 20 МБ; большой файл загружай отдельно через Studio PRO.")
            else: a.upload_link(chat,mode)
            return True
        source=video.get("file_id")
    elif text and mode!="banner_pro":
        match=re.search(r"https?://[^\s<>]+",text)
        if match and a.allowed(match.group(0).rstrip(".,!)]")): source=match.group(0).rstrip(".,!)]")
    if not source: a.send(chat,"Отправь видео или поддерживаемую ссылку." if mode!="banner_pro" else "Отправь основное видео."); return True
    if mode=="studio_batch":
        with guard:
            batch=batches.setdefault(chat,[])
            if len(batch)<3: batch.append(source)
            n=len(batch)
        a.send(chat,f"В пакете {n}/3 видео.",{"inline_keyboard":[[key("Начать","studio_batch_run")],[key("Отмена","studio_menu")]]})
    else: a.submit(chat,mode,source)
    return True
def sample(a,src,t):
    raw=a.ff("-ss",max(0,t),"-i",src,"-frames:v","1","-vf","scale=320:180:force_original_aspect_ratio=decrease","-f","image2pipe","-vcodec","mjpeg","pipe:1",timeout=25)
    return Image.open(BytesIO(raw)).convert("RGB")
def middle_slots(dur,length,count):
    if dur<length: raise RuntimeError("Исходник короче выбранного клипа.")
    if count<1: raise ValueError("Invalid clip count")
    last=max(0.,dur-length)
    # Keep whole clips in the middle 60% where possible. Short sources may overlap.
    lo,hi=.2*dur,.8*dur-length
    if hi<lo: lo,hi=.2*last,.8*last
    if count==1: return [(lo,(lo+hi)/2,hi)]
    gap=(hi-lo)/(count-1)
    # Candidate ranges cannot touch each other on a sufficiently long source.
    jitter=min(gap*.3,max(0.,(gap-length)/2))
    return [(max(lo,lo+i*gap-jitter),lo+i*gap,min(hi,lo+i*gap+jitter)) for i in range(count)]
def activity_score(a,src,dur,audio,start,length):
    sound=motion=0.
    try:
        from PIL import ImageChops
        im1=sample(a,src,start+min(1,length/4))
        im2=sample(a,src,min(dur-.05,start+min(4,length/2)))
        motion=ImageStat.Stat(ImageChops.difference(im1.resize((80,45)),im2.resize((80,45))).convert("L")).mean[0]/255
    except Exception: pass
    if audio:
        try:
            raw=a.ff("-ss",start,"-i",src,"-t",min(5,length),"-vn","-ac","1","-ar","4000","-f","s16le","pipe:1",timeout=30)
            samples=array("h",raw[:len(raw)//2*2])[::16]
            if samples: sound=min(1.,math.sqrt(sum(v*v for v in samples)/len(samples))/6500)
        except Exception: pass
    return round(min(100,100*(.55*sound+.45*min(1,motion*4))))
def choose(a,src,dur,audio,p):
    length=p["length"]; count=p["count"]
    if dur<length: raise RuntimeError("Исходник короче выбранного клипа.")
    last=max(0,dur-length)
    if not p["viral"]:
        even=[round(last*i/max(1,count-1),3) for i in range(count)]
        return [(s,activity_score(a,src,dur,audio,s,length) if p["score"] else None) for s in even]
    picked=[]
    for lo,center,hi in middle_slots(dur,length,count):
        candidates=sorted(set(round(x,3) for x in (lo,center,hi)))
        if len(candidates)==1 and not p["score"]: 
            picked.append((round(center,3),None)); continue
        ranked=[(activity_score(a,src,dur,audio,start,length),-abs(start-center),start) for start in candidates]
        score,_,start=max(ranked)
        picked.append((start,score))
    return picked
def focus_point(a,src,start,length):
    # Sampled face-aware crop, not real-time person tracking.
    try:
        import cv2, numpy as np
        cv2.setNumThreads(1)
        detector=cv2.CascadeClassifier(cv2.data.haarcascades+"haarcascade_frontalface_default.xml")
        centers=[]
        for delta in (1,min(5,length/2),max(1,length-2)):
            frame=sample(a,src,start+delta)
            faces=detector.detectMultiScale(np.asarray(frame.convert("L")),scaleFactor=1.1,minNeighbors=4,minSize=(20,20))
            if len(faces):
                x,y,w,h=max(faces,key=lambda r:r[2]*r[3]); centers.append(((x+w/2)/frame.width,(y+h/2)/frame.height))
        if centers: return tuple(sorted(c[i] for c in centers)[len(centers)//2] for i in (0,1))
    except Exception as e: logging.info("Face focus fallback: %s",type(e).__name__)
    return (.5,.5)
def crop_filter(w,h,point=(.5,.5),sharp=False):
    x,y=point
    return f"scale=w='max(2,trunc(iw*sar/2)*2)':h=ih:flags=lanczos,setsar=1,crop=w='max(2,trunc(min(iw,ih*{w}/{h})/2)*2)':h='max(2,trunc(min(ih,iw*{h}/{w})/2)*2)':x='max(0,min(iw-ow,iw*{x:.4f}-ow/2))':y='max(0,min(ih-oh,ih*{y:.4f}-oh/2))',scale={w}:{h}:flags=lanczos,setsar=1"+(",unsharp=5:5:0.6:5:5:0.0" if sharp else "")
def subtitle_text(path):
    if not path or not path.exists(): return ""
    return " ".join(line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip() and not line.isdigit() and "-->" not in line)
def style_filter(path,style):
    color,size={"classic":("&H00FFFFFF",17),"green":("&H0069FF9B",19),"yellow":("&H0000FFFF",19),"large":("&H00FFFFFF",24)}[style]
    return f"subtitles={path}:force_style='FontName=DejaVu Sans,FontSize={size},PrimaryColour={color},OutlineColour=&H00101010,BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV=30,Bold=1'"
def tts_track(a,srt,length,folder):
    # Russian synthetic speech, time-aligned to recognized/translated subtitle cues.
    rate=24000; out=bytearray(int(length*rate)*2)
    if not srt: return None
    def sec(t):
        h,m,s=t.replace(",",".").split(":"); return int(h)*3600+int(m)*60+float(s)
    for i,block in enumerate(srt.read_text(encoding="utf-8").strip().split("\n\n")):
        lines=block.splitlines()
        if len(lines)<3 or "-->" not in lines[1]: continue
        start,end=map(sec,lines[1].split(" --> ")); text=" ".join(lines[2:])[:500]
        if start>=length or end<=start: continue
        wav=folder/f"tts-{i}.wav"
        proc=subprocess.run(["espeak-ng","-v","ru","-s","165","-w",str(wav),"--stdin"],input=text.encode(),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=30)
        if proc.returncode or not wav.exists(): continue
        with wave.open(str(wav)) as f: speech=f.getnframes()/f.getframerate()
        span=min(length,end)-start
        ratio=max(1.,speech/max(.1,span))
        factors=[]
        while ratio>2: factors.append("atempo=2"); ratio/=2
        factors.append(f"atempo={ratio:.4f}")
        raw=a.ff("-i",wav,"-af",",".join(factors),"-t",span,"-ar",rate,"-ac","1","-f","s16le","pipe:1",timeout=45)
        pos=int(start*rate)*2; n=min(len(raw),len(out)-pos)
        out[pos:pos+n]=raw[:n]
    path=folder/"dub.wav"
    with wave.open(str(path),"wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(out)
    return path
def silence_ranges(a,src,start,length,audio):
    if not audio: return [(0.,length)]
    # Analyze only clip-sized audio in bounded memory; discard long quiet spans.
    raw=a.ff("-ss",start,"-i",src,"-t",length,"-vn","-ac","1","-ar","4000","-f","s16le","pipe:1",timeout=60)
    values=array("h",raw[:len(raw)//2*2]); step=1000
    active=[]
    for i in range(0,len(values),step):
        v=values[i:i+step]
        if v and math.sqrt(sum(x*x for x in v)/len(v))>=180: active.append((max(0,i/4000-.15),min(length,(i+len(v))/4000+.15)))
    merged=[]
    for s,e in active:
        if merged and s-merged[-1][1]<.65: merged[-1]=(merged[-1][0],e)
        else: merged.append((s,e))
    return [(s,e) for s,e in merged if e-s>=.25][:60] or [(0.,length)]
def render_clip(a,src,start,length,folder,audio,p,srt=None):
    w,h=FORMATS[p["format"]]; out=folder/"clip.mp4"
    point=focus_point(a,src,start,length) if p["focus"] else (.5,.5)
    split=p.get("split_path") if p["split"] else None
    music=p.get("music_path") if p["music"] else None
    if p["split"] and (not split or not Path(split).exists()): raise RuntimeError("Загрузи второе видео в Studio PRO → Звук.")
    if p["music"] and (not music or not Path(music).exists()): raise RuntimeError("Загрузи музыку в Studio PRO → Звук.")
    dub=tts_track(a,srt,length,folder) if p["dub"] and srt else None
    args=["-ss",start,"-i",src]; next_idx=1
    split_idx=music_idx=dub_idx=None
    if split: split_idx=next_idx; next_idx+=1; args+=["-stream_loop","-1","-i",split]
    if music: music_idx=next_idx; next_idx+=1; args+=["-stream_loop","-1","-i",music]
    if dub: dub_idx=next_idx; next_idx+=1; args+=["-i",dub]
    filters=[]; base=crop_filter(w,h//2 if split else h,point,p["upscale"])
    if p["stabilize"]: base="deshake=rx=16:ry=16,"+base
    colors={"cinema":"eq=contrast=1.10:saturation=0.90:brightness=-0.015","warm":"colorbalance=rs=.05:gs=.01:bs=-.04","vivid":"eq=contrast=1.08:saturation=1.25"}
    if p["color"] in colors: base+=","+colors[p["color"]]
    # Reduce interpolation work before the final upscale when using 60 fps.
    if p["smooth"]: base="scale=720:-2:flags=fast_bilinear,minterpolate=fps=60:mi_mode=mci:mc_mode=aobmc:me_mode=bidir,"+base
    else: base+=",fps=30"
    filters.append("[0:v]"+base+"[v0]")
    video="v0"
    if split:
        filters.append(f"[{split_idx}:v]"+crop_filter(w,h//2)+(",fps=60" if p["smooth"] else ",fps=30")+"[v1]")
        filters.append("[v0][v1]vstack=inputs=2:shortest=1[vstack]"); video="vstack"
    if srt and p["subtitles"]: filters.append(f"[{video}]"+style_filter(srt,p["style"])+"[vsub]"); video="vsub"
    audio_label=None
    if dub_idx is not None: filters.append(f"[{dub_idx}:a]aresample=48000,apad[voice]"); audio_label="voice"
    elif audio:
        af="aresample=48000"
        if p["clean"]: af+=",afftdn=nf=-25,highpass=f=80,acompressor=threshold=0.125:ratio=3"
        filters.append("[0:a]"+af+"[voice]"); audio_label="voice"
    if music_idx is not None:
        filters.append(f"[{music_idx}:a]aresample=48000,volume=0.15[music]")
        if audio_label:
            filters.append(f"[{audio_label}][music]amix=inputs=2:duration=first:dropout_transition=2[amix]"); audio_label="amix"
        else: audio_label="music"
    args+=["-t",length,"-filter_complex",";".join(filters),"-map",f"[{video}]"]
    if audio_label: args+=["-map",f"[{audio_label}]","-c:a","aac","-b:a","192k"]
    args+=["-c:v","libx264","-threads","1","-preset","veryfast","-crf","18","-pix_fmt","yuv420p","-movflags","+faststart",out]
    a.ff(*args,timeout=1800)
    if p["silence"] and audio:
        ranges=silence_ranges(a,src,start,length,audio)
        if ranges and sum(e-s for s,e in ranges)<length-.3:
            # Trim the already subtitled result, keeping audio and burned captions in sync.
            temp=folder/"trimmed.mp4"; parts=[]; inputs=[]
            for i,(s,e) in enumerate(ranges):
                parts.append(f"[0:v]trim=start={s}:end={e},setpts=PTS-STARTPTS[v{i}]")
                if audio_label:
                    parts.append(f"[0:a]atrim=start={s}:end={e},asetpts=PTS-STARTPTS[a{i}]"); inputs.append(f"[v{i}][a{i}]")
                else: inputs.append(f"[v{i}]")
            parts.append("".join(inputs)+f"concat=n={len(ranges)}:v=1:a={int(bool(audio_label))}[v]"+("[a]" if audio_label else ""))
            cmd=["-i",out,"-filter_complex",";".join(parts),"-map","[v]"]
            if audio_label: cmd+=["-map","[a]","-c:a","aac","-b:a","192k"]
            a.ff(*cmd,"-c:v","libx264","-threads","1","-preset","veryfast","-crf","18","-pix_fmt","yuv420p","-movflags","+faststart",temp,timeout=1800)
            temp.replace(out)
    return out
def cover_frame(a,path,folder,dur):
    frames=[]
    for t in (min(.4,dur/4),dur/2,max(0,dur-.5)):
        try:
            im=sample(a,path,t); score=ImageStat.Stat(im.convert("L").filter(ImageFilter.FIND_EDGES)).var[0]; frames.append((score,t))
        except Exception: pass
    if not frames: return None
    target=folder/"cover.jpg"
    a.ff("-ss",max(frames)[1],"-i",path,"-frames:v","1","-q:v","2",target,timeout=45)
    return target
def load(a,source,folder):
    if isinstance(source,dict):
        src=folder/"source.mp4"; shutil.move(source["path"],src); return src
    if a.allowed(source):
        download_dir=folder/"download"; download_dir.mkdir(); return a.download_url(source,download_dir,hq=True)
    src=folder/"source.mp4"; a.download(source,src); return src
def process(a,chat,mode,source,p):
    p=p or snapshot(chat)
    if mode=="studio_batch":
        for i,s in enumerate(source,1):
            a.send(chat,f"📦 Видео {i}/{len(source)}")
            try: process(a,chat,"studio",s,p)
            except Exception as e: a.send(chat,"Не удалось обработать одно видео: "+str(e)[:180])
        a.send(chat,"Пакет завершён.",a.menu()); return
    with tempfile.TemporaryDirectory(prefix="neopy-pro-") as tmp:
        folder=Path(tmp); src=load(a,source,folder); dur,audio,w,h=a.probe(src)
        if mode=="banner_pro":
            ad=Path("/app/banner.mp4")
            if not ad.exists(): raise RuntimeError("Рекламный файл отсутствует.")
            a.insert(chat,src,ad,folder,position=p["position"],scale=p["size"],anchor=p["anchor"]); return
        a.send(chat,"💎 Studio PRO: выбираю моменты. Обработка выполняется локально.")
        moments=choose(a,src,dur,audio,p)
        for i,(start,score) in enumerate(moments,1):
            sub=folder/f"clip-{i}"; sub.mkdir()
            a.send(chat,f"⚙️ Studio PRO • {i}/{len(moments)}")
            srt=None; note=""
            if p["subtitles"] or p["dub"] or p["description"]:
                try: srt=a.subs(src,start,sub,audio,length=p["length"])
                except Exception: note="\n⚠️ Распознавание или перевод не удалось."
            if p["dub"] and not srt: note+="\n⚠️ Нет текста для озвучки; сохранён исходный звук."
            output=render_clip(a,src,start,p["length"],sub,audio,p,srt)
            duration,_,ww,hh=a.probe(output)
            if (ww,hh)!=FORMATS[p["format"]]: raise RuntimeError("Не пройдена проверка формата.")
            caption=f"💎 Studio PRO {i}/{len(moments)}\n{ww}×{hh} • {duration:.1f} с • {p['format']}"+note
            if p["score"] and score is not None: caption+=f"\n📊 Индекс активности: {score}/100 (эвристика)"
            if p["description"]:
                words=subtitle_text(srt).split()
                title=" ".join(words[:9]) if words else f"Фрагмент {i}"
                caption+="\n📝 "+title[:100]+"\n"+" ".join(words[:35])[:220]+"\n#NEOPY #shorts #видео"
            if p["cover"]:
                try:
                    cover=cover_frame(a,output,sub,duration)
                    if cover:
                        with cover.open("rb") as f: a.api("sendPhoto",{"chat_id":chat,"caption":f"Обложка {i}"},{"photo":(cover.name,f,"image/jpeg")})
                except Exception: a.send(chat,"Обложку не удалось отправить.")
            if p["cloud"]:
                k=a.transfer_result(chat,output,caption)
                with guard: history.setdefault(chat,[]).append((k,f"Studio PRO • клип {i}")); history[chat]=history[chat][-10:]
            else: a.sendvideo(chat,output,caption)
            shutil.rmtree(sub)
        a.send(chat,"✅ Studio PRO: обработка завершена.",a.menu())

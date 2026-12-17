"""Telegram Web App. Authorization is verified server-side using the bot token."""
import json, time, hashlib, hmac
from urllib.parse import parse_qsl
from pathlib import Path
from flask import request, Response
import studio

def authenticate(raw,token,now=None):
    if not token or not raw or len(raw)>16384: return None
    try:
        pairs=parse_qsl(raw,keep_blank_values=True,strict_parsing=True,max_num_fields=40)
        fields=dict(pairs)
        if len(fields)!=len(pairs): return None
        given=fields.pop("hash")
        check="\n".join(f"{k}={fields[k]}" for k in sorted(fields))
        key=hmac.new(b"WebAppData",token.encode(),hashlib.sha256).digest()
        expected=hmac.new(key,check.encode(),hashlib.sha256).hexdigest()
        if not hmac.compare_digest(given,expected): return None
        now=time.time() if now is None else now
        auth=int(fields["auth_date"])
        if auth>now+60 or now-auth>3600: return None
        user=json.loads(fields["user"])
        uid=user["id"]
        if type(uid) is not int or uid<=0: return None
        return uid
    except (ValueError,TypeError,KeyError,OverflowError): return None

def validate_profile(data):
    if not isinstance(data,dict): raise ValueError("Неверные настройки.")
    p={}
    for k,v in data.items():
        if k not in studio.OPTIONS or not any(type(v) is type(x) and v==x for x in studio.OPTIONS[k]): raise ValueError("Неверный параметр: "+str(k)[:40])
        p[k]=v
    return p

def job_profile(chat,settings):
    p=studio.snapshot(chat)
    p.update(validate_profile(settings))
    return p

def mount(a):
    app=a.app
    @app.get("/mini")
    def mini_page():
        return Response(Path(__file__).with_name("mini.html").read_text(encoding="utf-8"),mimetype="text/html",headers={"Cache-Control":"no-store","Referrer-Policy":"no-referrer","X-Content-Type-Options":"nosniff","Content-Security-Policy":"default-src 'self'; script-src 'self' https://telegram.org 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors https://web.telegram.org https://*.telegram.org; base-uri 'none'; form-action 'none'"})
    @app.route("/mini/api",methods=["POST"])
    def mini_api():
        # No client-provided chat ID is trusted; no token is exposed to the browser.
        chat=authenticate(request.headers.get("X-Telegram-Init-Data",""),a.TOKEN)
        if not chat: return {"error":"Открой Mini App из Telegram заново."},401
        data=request.get_json(silent=True)
        if not isinstance(data,dict): return {"error":"Неверный запрос."},400
        action=data.get("action")
        if action=="state":
            with a.lock: active=chat in a.busy
            p=studio.snapshot(chat)
            with studio.guard: history=list(studio.history.get(chat,[]))
            with a.lock: items=[{"title":title,"url":"/result/"+key} for key,title in history if key in a.results and a.results[key][1]>time.time()]
            return {"profile":{k:p[k] for k in studio.DEFAULT},"assets":{"music":bool(p["music_path"]),"split":bool(p["split_path"])},"busy":active,"history":items,"limits":{m:a.upload_gb(m) for m in a.UPLOAD_MODES},"version":a.VERSION}
        if action not in ("upload","link","save","telegram_file"): return {"error":"Неизвестная операция."},400
        try: settings=validate_profile(data.get("profile",{}))
        except ValueError as e: return {"error":str(e)},400
        mode=data.get("mode","studio")
        if mode not in a.UPLOAD_MODES: return {"error":"Неверный режим."},400
        if action=="save":
            with studio.guard: studio.profiles.setdefault(chat,{}).update(settings)
            return {"ok":True}
        if action=="telegram_file":
            with studio.guard: studio.profiles.setdefault(chat,{}).update(settings)
            a.modes[chat]=mode
            return {"ok":True}
        profile=job_profile(chat,settings) if mode in ("studio","banner_pro") else None
        if action=="upload":
            if mode in ("banner","banner_pro") and not Path("/app/banner.mp4").exists(): return {"error":"Рекламный файл отсутствует."},503
            with a.lock: a.cleanup_uploads()
            ticket=a.make_upload_ticket(chat,mode,profile={k:profile[k] for k in studio.DEFAULT} if profile else None)
            return {"url":"/upload/"+ticket,"max_gb":a.upload_gb(mode)}
        url=data.get("url","")
        if mode not in ("ai","ai_express","studio") or not isinstance(url,str) or len(url)>4096 or not a.allowed(url.strip()):
            return {"error":"Нужна поддерживаемая ссылка и режим ИИ или Studio PRO."},400
        if not a.submit(chat,mode,url.strip(),profile,notify=False): return {"error":"Уже есть активная задача или очередь заполнена."},409
        return {"ok":True}

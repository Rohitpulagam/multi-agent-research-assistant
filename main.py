import json
import os
import time
import sqlite3
import secrets
import hashlib
import threading
import queue
import uuid
from pathlib import Path
from contextlib import closing
from fastapi import FastAPI, HTTPException, Request, Depends, Form, File, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import research as r
from ranking import rank

app = FastAPI(title='ResearchMind')
app.mount('/static',StaticFiles(directory='static'),name='static')
DB = os.getenv('DB_PATH','sessions.sqlite')
CODE = os.getenv('LIVE_ACCESS_CODE','')
slots = threading.BoundedSemaphore(2)
lock = threading.Lock()
calls = []


def db(query,args=()):
    with closing(sqlite3.connect(DB,timeout=10)) as con, con:
        return con.execute(query,args).fetchall()


db('CREATE TABLE IF NOT EXISTS reports (id TEXT PRIMARY KEY, owner TEXT, created INTEGER, payload TEXT)')


def owner(request:Request):
    key = request.headers.get('x-session','')
    if not 32 <= len(key) <=128:
        raise HTTPException(401,'Missing browser session.')
    return hashlib.sha256(key.encode()).hexdigest()


def live(request):
    return bool(CODE and secrets.compare_digest(request.headers.get('x-code','').encode(),CODE.encode()))


def budget():
    with lock:
        now = time.time()
        calls[:] = [x for x in calls if x>now-3600]
        if len(calls)>=int(os.getenv('LIVE_ACTIONS_PER_HOUR','24')):
            raise HTTPException(429,'Hourly live action budget reached.')
        calls.append(now)


def check(request,mode,depth):
    if depth not in r.DEPTH or mode not in ('Web','PDF','Hybrid','Demo'):
        raise HTTPException(422,'Unknown mode or depth.')
    if mode in ('Web','Hybrid') and not (r.TAV and r.GEM and live(request)):
        raise HTTPException(403,'Web research requires both API secrets and the live access code.')
    if mode=='PDF' and CODE and not live(request):
        raise HTTPException(403,'Enter the presenter code in Settings to unlock PDF uploads.')
    if mode!='Demo' and (mode!='PDF' or (r.GEM and CODE)):
        budget()


@app.get('/')
def index():
    return FileResponse('static/index.html')


@app.get('/health')
def health():
    return {'ok':True,'web':bool(r.GEM and r.TAV and CODE),'pdfAI':bool(r.GEM and CODE),
            'model':r.MODEL,'semantic':bool(os.getenv('EMBED_MODEL')),
            'engine':os.getenv('ENGINE','langgraph'),'sample':r.SAMPLE}


class Question(BaseModel):
    topic:str=Field(min_length=3,max_length=260)
    depth:str='Standard'
    mode:str='Demo'


@app.post('/plan')
def planning(q:Question,request:Request,user=Depends(owner)):
    check(request,q.mode,q.depth)
    try:
        if q.mode=='PDF' and r.overview(q.topic):
            return [dict(role=role,query=query) for role,query in [
                ('Overview','Identify the central topic and purpose of the uploaded document.'),
                ('Key points','Explain the most important ideas in plain language.'),
                ('Reviewer','Identify conclusions and limitations.'),
                ('Examples','Identify concrete examples in the passages.')
            ][:r.DEPTH[q.depth][0]]]
        return r.plan(q.topic,q.depth,q.mode!='Demo' and live(request))
    except r.Problem:
        return r.plan(q.topic,q.depth,False)
    except Exception:
        raise HTTPException(502,'Planner unavailable. Retry or use Demo.')


def event(name,data):
    return f'event: {name}\ndata: {json.dumps(data)}\n\n'


@app.post('/research')
def research(request:Request,topic:str=Form(...,min_length=3,max_length=260),mode:str=Form(...),
             depth:str=Form(...),team:str=Form(...,max_length=5000),
             files:list[UploadFile]=File(default=[]),user=Depends(owner)):
    check(request,mode,depth)
    try:
        analysts = [r.Analyst(name=f'Analyst {i}',affiliation='ResearchMind',
                      role=a['role'].strip()[:60],description=a['query'].strip()[:280])
                    for i,a in enumerate(json.loads(team))]
        if not 1<=len(analysts)<=4 or not all(a.role and a.description for a in analysts):
            raise ValueError
    except Exception:
        raise HTTPException(422,'Supply 1–4 analysts, each with a role and query.')
    uploads = []
    if mode in ('PDF','Hybrid'):
        if not 1<=len(files)<=3:
            raise HTTPException(422,'Select 1–3 PDFs.')
        for file in files:
            raw = file.file.read(5_000_001)
            if len(raw)>5_000_000 or not raw.startswith(b'%PDF'):
                raise HTTPException(422,'Each PDF must be under 5 MB.')
            uploads.append((raw,Path(file.filename or 'paper.pdf').name[:100]))
    if not slots.acquire(False):
        raise HTTPException(429,'Both research slots are busy. Try again shortly.')
    events = queue.Queue()

    def emit(stage,message):
        events.put(event('step',dict(stage=stage,message=message)))

    def worker():
        try:
            passages = []
            if uploads:
                emit('Read','Extracting pages locally')
                try:
                    for raw,name in uploads:
                        passages.extend(r.pages(raw,name))
                except Exception:
                    raise r.Problem('Cannot read PDF. Use unlocked text PDFs up to 40 pages each.')
                if not passages:
                    raise r.Problem('No text found. Scanned PDFs need OCR first.')
            result = r.run(topic,mode,depth,analysts,passages,emit)
            result['id'] = uuid.uuid4().hex
            result['created'] = int(time.time())
            db('DELETE FROM reports WHERE created < ?', (result['created']-86400,))
            db('INSERT INTO reports VALUES(?,?,?,?)',(result['id'],user,result['created'],json.dumps(result)))
            events.put(event('done',result))
        except r.Problem as e:
            events.put(event('failure',str(e)))
        except Exception as e:
            events.put(event('failure',f'Research stopped ({type(e).__name__}). Check connectivity, model and dependencies.'))
        finally:
            slots.release()
            events.put(None)

    def stream():
        while True:
            try:
                msg = events.get(timeout=8)
            except queue.Empty:
                yield ': ping\n\n'
                continue
            if msg is None:
                break
            yield msg
    threading.Thread(target=worker,daemon=True).start()
    return StreamingResponse(stream(),media_type='text/event-stream',headers={'Cache-Control':'no-store','X-Accel-Buffering':'no'})


@app.get('/history')
def history(user=Depends(owner)):
    rows = db("SELECT id,created,json_extract(payload,'$.topic') FROM reports WHERE owner=? AND created>? ORDER BY created DESC LIMIT 30",(user,int(time.time())-86400))
    return [dict(id=i,created=t,topic=q) for i,t,q in rows]


@app.get('/reports/{rid}')
def report(rid:str,user=Depends(owner)):
    rows = db('SELECT payload FROM reports WHERE id=? AND owner=? AND created>?',(rid,user,int(time.time())-86400))
    if not rows:
        raise HTTPException(404,'Report unavailable or expired.')
    return json.loads(rows[0][0])


@app.delete('/reports/{rid}')
def delete(rid:str,user=Depends(owner)):
    db('DELETE FROM reports WHERE id=? AND owner=?',(rid,user))
    return {'deleted':True}


@app.post('/reports/{rid}/ask')
def chat(rid:str,q:Question,request:Request,user=Depends(owner)):
    result = report(rid,user)
    docs = result['docs']
    numbered = [dict(d,num=i) for i,d in enumerate(docs,1)]
    selected = numbered if r.overview(q.topic) else rank(q.topic,numbered,3)
    if not selected:
        return {'answer':'No matching passages in this report.'}
    if result['generated']:
        if not live(request):
            raise HTTPException(403,'Enter live access code.')
        budget()
        try:
            return {'answer':r.gemini('Answer using only passages. Cite original keys like [2]. If evidence is missing, say so. Return {"answer":"..."}.',
                 {'question':q.topic,'sources':{str(d['num']):d['text'] for d in selected}},[])['answer']}
        except Exception:
            return {'answer':'AI response unavailable. Original excerpts follow.\n'+'\n'.join(f"[{d['num']}] {d['text']}" for d in selected)}
    return {'answer':'\n\n'.join(f"[{d['num']}] {d['text']}" for d in selected)}

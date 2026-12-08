from __future__ import annotations
import base64,itertools,json,threading,time
from queue import Empty,Full,PriorityQueue,Queue
from urllib import request
import cv2
from .person_vlm import PERSON_PROMPT
from .scene_vlm import SCENE_PROMPT

class VlmScheduler:
    def __init__(self,url,model,max_pending=2):
        self.url,self.model=url,model;self.jobs=PriorityQueue(maxsize=max_pending);self.results=Queue();self.pending=set();self.seq=itertools.count();self.stop_event=threading.Event()
        threading.Thread(target=self._worker,daemon=True).start()
    def submit(self,key,rgb,priority):
        if key in self.pending:return False
        try:self.jobs.put_nowait((priority,next(self.seq),key,rgb.copy()));self.pending.add(key);return True
        except Full:return False
    def _worker(self):
        while not self.stop_event.is_set():
            try:_,_,key,rgb=self.jobs.get(timeout=.2)
            except Empty:continue
            try:self.results.put((key,self._ask(key,rgb),None))
            except Exception as exc:self.results.put((key,None,str(exc)))
            finally:self.pending.discard(key);self.jobs.task_done()
    def _ask(self,key,rgb):
        ok,jpg=cv2.imencode('.jpg',cv2.cvtColor(rgb,cv2.COLOR_RGB2BGR))
        if not ok:raise RuntimeError('JPEG encode failed')
        prompt=SCENE_PROMPT if key=='scene' else PERSON_PROMPT
        image='data:image/jpeg;base64,'+base64.b64encode(jpg).decode()
        body={"model":self.model,"messages":[{"role":"user","content":[{"type":"text","text":prompt},{"type":"image_url","image_url":{"url":image}}]}],"max_tokens":256,"stream":False}
        req=request.Request(self.url+'/v1/chat/completions',data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
        with request.urlopen(req,timeout=45) as res:text=json.loads(res.read())["choices"][0]["message"]["content"]
        a,b=text.find('{'),text.rfind('}')
        if a<0 or b<a:raise ValueError('VLM returned no JSON object')
        return json.loads(text[a:b+1])
    def close(self):self.stop_event.set()

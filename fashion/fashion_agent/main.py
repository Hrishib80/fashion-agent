"""Live host-camera fashion agent for SiMa.ai Modalix and Neat Insight."""
from __future__ import annotations
import argparse,json,threading,time
from dataclasses import asdict,dataclass,field,replace
from pathlib import Path
import cv2,uvicorn
from fastapi import FastAPI,HTTPException
from fastapi.responses import HTMLResponse,Response
from pydantic import BaseModel
from . import detector
from .appearance_analyzer import analyze_visible_outfit,crop_with_context
from .camera import camera_to_rtsp,neat_source_transport,validate_live_source
from .config import load_settings
from .face_detector import LiveRetinaFace
from .face_features import visible_face_context
from .occasion import OCCASIONS,make_occasion
from .overlay import insight_objects
from .recommendation import RecommendationEngine
from .ui import HTML as LIVE_HTML
from .state import OccasionState,PersonState,RecommendationState,SceneState
from .streaming import send_metadata
from .tracker import PeopleTracker
from .vlm_scheduler import VlmScheduler
from .speechmatics import SpeechmaticsClient,SpeechmaticsError,spoken_top_two
from .context_parser import parse_outfit_request
from .conversation import Conversation
from .ai_chat import FashionChatModel
from .agent_router import TextAgentRouter

@dataclass
class RuntimeState:
    status:str="starting"; selected_track_id:int|None=None; people:dict[int,PersonState]=field(default_factory=dict)
    scene:SceneState=field(default_factory=SceneState);occasion:OccasionState=field(default_factory=OccasionState)
    recommendation:RecommendationState=field(default_factory=RecommendationState);errors:list[str]=field(default_factory=list)
    frame_width:int=1280;frame_height:int=720
    occasion_confirmed:bool=False;recommendation_requested:bool=False;recommendation_pending:bool=False

S=RuntimeState();LOCK=threading.RLock();TRACKER=PeopleTracker(.30,15);VLM=None;FACE=None;RECOMMENDER=None;AI_CHAT=None;ARGS=None;LAST_SCENE=0.
SPEECH=SpeechmaticsClient()
CHATS:dict[int,Conversation]={}
AGENT_ROUTER=TextAgentRouter()
LATEST_FRAME_JPEG=None;LATEST_FRAME_AT=0.

class ChatRequest(BaseModel):
    message:str
    include_more:bool=False

def occasion_from_message(message):
    return parse_outfit_request(message)[0]

def as_string_list(value):
    if isinstance(value,list):return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value,str):return [item.strip() for item in value.split(',') if item.strip()]
    return []

def choose_track(tracks,w,h):
    if not tracks:return None
    return next((t for t in tracks if t.track_id==S.selected_track_id),None)


def chat_for(track_id, create=True):
    if track_id is None: return None
    session=CHATS.get(track_id)
    if session is None and create:
        session=Conversation(track_id=track_id);CHATS[track_id]=session
    return session

def chat_payload(track_id):
    session=chat_for(track_id)
    return {"selected":track_id,"history":list(session.history) if session else [],"context":dict(session.context) if session else {}}

def select_track(track_id):
    if track_id not in S.people:raise KeyError(track_id)
    if S.selected_track_id==track_id:return False
    S.selected_track_id=track_id;S.recommendation_requested=False;S.recommendation_pending=False
    session=chat_for(track_id)
    S.occasion=session.occasion if session and session.occasion else make_occasion("smart-casual")
    S.occasion_confirmed=bool(session and session.occasion)
    person=S.people[track_id]
    S.recommendation=person.recommendation or RecommendationState("Waiting for a recommendation")
    for tid,item in S.people.items():item.selected=tid==track_id
    return True


def person_at(people,x,y):
    matches=[p for p in people.values() if p.bbox[0]<=x<=p.bbox[2] and p.bbox[1]<=y<=p.bbox[3]]
    if not matches:return None
    return min(matches,key=lambda p:(p.bbox[2]-p.bbox[0])*(p.bbox[3]-p.bbox[1]))
def apply_vlm_results():
    while VLM and not VLM.results.empty():
        key,value,error=VLM.results.get_nowait()
        if error:
            S.errors.append(error)
            if key.startswith('person:'):S.recommendation_pending=False
            continue
        if key=='scene':
            value['dominant_colors']=as_string_list(value.get('dominant_colors'))
            value['style_context']=as_string_list(value.get('style_context'))
            for name,val in value.items():
                if hasattr(S.scene,name):setattr(S.scene,name,val)
            S.scene.timestamp=time.time()
        elif key.startswith('person:'):
            tid=int(key.split(':')[1]);p=S.people.get(tid)
            if p:
                for field_name in ('dominant_colors','accessories','patterns','layers'):
                    value[field_name]=as_string_list(value.get(field_name))
                p.clothing_context=value;p.fashion_context=value;p.last_analysis=time.time();p.analysis_pending=False
                if tid==S.selected_track_id:S.recommendation_pending=False

def analyze_face(frame,p):
    if not FACE:return
    x1,y1,x2,y2=p.bbox;roi=frame[y1:y2,x1:x2]
    if roi.size==0:return
    detections=FACE.detect(roi)
    if not detections:return
    d=max(detections,key=lambda x:x['score']);box=[int(v) for v in d['box']]
    fx1,fy1,fx2,fy2=x1+box[0],y1+box[1],x1+box[2],y1+box[3]
    raw=d.get('landmarks'); names=['left_eye','right_eye','nose','left_mouth','right_mouth'];marks={}
    if raw is not None:
        pts=raw.reshape(5,2);marks={name:(x1+int(pt[0]),y1+int(pt[1])) for name,pt in zip(names,pts)}
    p.face_bbox=(fx1,fy1,fx2,fy2);p.face_landmarks=marks
    local=frame[max(y1,fy1):min(y2,fy2),max(x1,fx1):min(x2,fx2)]
    p.face_context=visible_face_context(local,marks,float(d['score']))

def publish(runtime,sample,boxes):
    global LAST_SCENE,LATEST_FRAME_JPEG,LATEST_FRAME_AT
    frame=detector.tensor_bgr_from_decoded(detector.frame_tensor_from_sample(sample));rgb=cv2.cvtColor(frame,cv2.COLOR_BGR2RGB);now=time.time()
    people=[b for b in boxes if int(b['class_id'])==0 and float(b['score'])>=ARGS.confidence][:100]
    tracks=TRACKER.update(people,int(sample.frame_id));selected=choose_track(tracks,frame.shape[1],frame.shape[0]);active=set()
    with LOCK:
        S.frame_width,S.frame_height=frame.shape[1],frame.shape[0]
        apply_vlm_results();S.status='active' if tracks else 'waiting-for-person'
        if selected:S.selected_track_id=selected.track_id
        for t in tracks:
            tid=t.track_id;active.add(tid);bbox=tuple(map(int,(t.x1,t.y1,t.x2,t.y2)))
            p=S.people.get(tid,PersonState(tid,bbox,t.score,now));p.bbox=bbox;p.confidence=t.score;p.last_seen=now;p.selected=tid==S.selected_track_id
            cx,cy=(bbox[0]+bbox[2])/2,(bbox[1]+bbox[3])/2
            p.in_focus_zone=(.25*frame.shape[1]<=cx<=.75*frame.shape[1] and .175*frame.shape[0]<=cy<=.825*frame.shape[0]);S.people[tid]=p
        S.people={tid:p for tid,p in S.people.items() if now-p.last_seen<2}
        if not S.people:S.recommendation_pending=False
        for tid,person in S.people.items():person.selected=tid==S.selected_track_id
        p=S.people.get(S.selected_track_id)
        if p and now-LATEST_FRAME_AT>=1:
            preview=frame
            if frame.shape[1]>640:preview=cv2.resize(frame,(640,int(frame.shape[0]*640/frame.shape[1])))
            ok,jpg=cv2.imencode('.jpg',preview,[int(cv2.IMWRITE_JPEG_QUALITY),72])
            if ok:LATEST_FRAME_JPEG=jpg.tobytes();LATEST_FRAME_AT=now
        analyze_requested=p and (p.clothing_context is None or (S.occasion_confirmed and (S.recommendation_requested or p.last_analysis is None or now-p.last_analysis>=ARGS.person_analysis_ttl)))
        if analyze_requested:
            analyze_face(frame,p);crop=crop_with_context(rgb,p.bbox,.20)
            p.clothing_context=analyze_visible_outfit(cv2.cvtColor(crop,cv2.COLOR_RGB2BGR));p.last_analysis=now
            p.analysis_pending=VLM.submit(f'person:{p.track_id}',crop,0) if VLM else False
            S.recommendation_requested=False;S.recommendation_pending=p.analysis_pending
        if VLM and S.occasion_confirmed and now-LAST_SCENE>=ARGS.scene_interval:
            if VLM.submit('scene',rgb,1):LAST_SCENE=now
        if p and S.occasion_confirmed and p.clothing_context:S.recommendation=RECOMMENDER.generate(S.scene,S.occasion,p);p.recommendation=S.recommendation
        elif p and not S.occasion_confirmed:S.recommendation=RecommendationState('Confirm the occasion to generate attire advice.')
        elif p:S.recommendation=RecommendationState('Analyzing the selected outfit…')
        else:S.recommendation=RecommendationState('Live stream active. Click a detected person to receive recommendations.')
        context={'occasion':S.occasion.occasion,'selected':f'person_{S.selected_track_id}' if S.selected_track_id else None,'agents':S.recommendation.routes,
                 'recommendation':S.recommendation.text,'recommendation_timestamp':S.recommendation.timestamp}
        objects=insight_objects(S.people,S.selected_track_id)
        if ARGS.show_focus_zone and p is None:
            fw,fh=frame.shape[1],frame.shape[0]
            objects.append({'id':'focus_zone','label':'FOCUS ZONE','confidence':1.0,'bbox':[.25*fw,.175*fh,.5*fw,.65*fh]})
        send_metadata(runtime,sample,objects,context)

HTML='''<!doctype html><meta charset=utf-8><title>Live Fashion Agent</title><style>body{margin:0;background:#07131f;color:#eef;font:15px system-ui}.g{display:grid;grid-template-columns:2fr 1fr;gap:12px;padding:12px}iframe,.p{height:92vh;width:100%;border:1px solid #345;border-radius:12px;box-sizing:border-box;background:#10243a}.p{padding:18px;height:auto}button,select{padding:8px;margin:3px;background:#24445f;color:white;border:1px solid #678}h3{margin-bottom:5px}</style><div class=g><iframe src="__VIEWER__" allow=autoplay></iframe><div class=p><h2>LIVE FASHION AGENT</h2><div id=status></div><h3>Occasion</h3><select id=occasion></select><button onclick=setOcc()>Set</button><h3>Selected</h3><div id=selected>-</div><h3>Current outfit</h3><div id=current>-</div><h3>Face context</h3><div id=face>-</div><h3>Agents</h3><div id=routes>-</div><h3>Recommendation</h3><div id=rec>-</div><h3>People</h3><div id=people>-</div></div></div><script>let opts=__OCCASIONS__;occasion.innerHTML=opts.map(x=>`<option>${x}</option>`).join('');async function setOcc(){await fetch('/api/occasion/'+occasion.value,{method:'POST'})}async function tick(){let s=await(await fetch('/api/state')).json(),p=s.people[s.selected_track_id];status.textContent=s.status;selected.textContent=s.selected_track_id?'person_'+s.selected_track_id:'-';current.textContent=p&&p.clothing_context?JSON.stringify(p.clothing_context):'-';face.textContent=p&&p.face_context?JSON.stringify(p.face_context):'-';routes.textContent=s.recommendation.routes.join(' | ');rec.textContent=s.recommendation.text;people.innerHTML=Object.values(s.people).map(x=>`<button onclick="fetch('/api/select/${x.track_id}',{method:'POST'})">person_${x.track_id}</button>`).join('');setTimeout(tick,500)}tick()</script>'''
HTML=LIVE_HTML

def web(viewer):
    app=FastAPI()
    @app.get('/',response_class=HTMLResponse)
    def index():return HTMLResponse(HTML.replace('__VIEWER__',viewer).replace('__OCCASIONS__',json.dumps(sorted(OCCASIONS))),headers={'Cache-Control':'no-store, max-age=0'})
    @app.post('/api/select-at')
    def select_at(x:float,y:float):
        if not 0<=x<=1 or not 0<=y<=1:raise HTTPException(400,'x and y must be normalized from 0 to 1')
        with LOCK:
            person=person_at(S.people,x*S.frame_width,y*S.frame_height)
            if person is None:raise HTTPException(404,'No tracked person at that location')
            changed=select_track(person.track_id)
            return {'changed':changed,**chat_payload(person.track_id)}
    @app.get('/api/state')
    def state():
        with LOCK:return asdict(S)
    @app.get('/api/chat/session')
    def chat_session_state():
        with LOCK:return chat_payload(S.selected_track_id)
    @app.post('/api/select/{tid}')
    def select(tid:int):
        with LOCK:
            try:changed=select_track(tid)
            except KeyError:raise HTTPException(404,'Tracked person is no longer visible')
            return {'changed':changed,**chat_payload(tid)}
    @app.post('/api/occasion/{value}')
    def occasion(value:str):
        try:S.occasion=make_occasion(value)
        except ValueError as e:raise HTTPException(400,str(e))
        S.occasion_confirmed=False;return asdict(S.occasion)
    @app.post('/api/recommend')
    def recommend():
        with LOCK:
            if S.selected_track_id not in S.people:raise HTTPException(400,'Select a visible person first')
            S.occasion_confirmed=True;S.recommendation_requested=True;S.recommendation_pending=True
            S.recommendation=RecommendationState('Analyzing the selected outfit…')
            return {'accepted':True,'selected':S.selected_track_id,'occasion':S.occasion.occasion}
    @app.post('/api/refresh')
    def refresh():return recommend()
    @app.get('/api/speech/status')
    def speech_status():return {'configured':SPEECH.configured,'voice':SPEECH.voice,'response_deadline_seconds':30}
    @app.post('/api/speech/token')
    def speech_token():
        try:return {'token':SPEECH.temporary_realtime_key(),'url':'wss://global.rt.speechmatics.com/v2'}
        except SpeechmaticsError as exc:raise HTTPException(503,str(exc))
    @app.post('/api/speech/recommendation')
    def speech_recommendation():
        with LOCK:
            p=S.people.get(S.selected_track_id);r=p.recommendation if p and p.recommendation else S.recommendation
            script=spoken_top_two(r.priorities)
        try:return Response(SPEECH.synthesize(script),media_type='audio/wav',headers={'Cache-Control':'private, max-age=600','X-Spoken-Items':'2'})
        except SpeechmaticsError as exc:raise HTTPException(503,str(exc))
    @app.post('/api/chat')
    def chat(request:ChatRequest):
        message=request.message.strip()
        if not message:raise HTTPException(400,'Message cannot be empty')
        with LOCK:
            track_id=S.selected_track_id;p=S.people.get(track_id);chat_session=chat_for(track_id)
            if p is None or chat_session is None:raise HTTPException(400,'Select a visible person first')
            if p.clothing_context is None:S.occasion_confirmed=True;S.recommendation_requested=True
        route=AGENT_ROUTER.route(message,chat_session.occasion is not None)
        if not route.supported:
            reply='I cannot determine a person’s mood or emotions from the video. I can assess visible clothing and suggest fashion for an occasion.' if route.intent=='visual_emotion_inference' else 'Only FashionAgent is available right now. Ask about an outfit, occasion, venue, color, weather, or style for the selected person.'
            return {**route.as_dict(),'reply':reply,'priorities':[],'has_more':False,**chat_payload(track_id),'fashion_components':[],'ai_generated':False,'ai_note':None}
        deadline=time.monotonic()+5
        while p.clothing_context is None and time.monotonic()<deadline:time.sleep(.1)
        llm_context={}
        if AI_CHAT and not request.include_more:
            try:llm_context=AI_CHAT.parse_context(message,chat_session.context)
            except Exception as exc:S.errors.append(f'context parser fallback: {type(exc).__name__}')
        with LOCK:
            if S.selected_track_id!=track_id:raise HTTPException(409,'Selected person changed; submit the message again')
            p=S.people.get(track_id)
            if p is None:raise HTTPException(409,'Selected person is no longer visible')
            result=chat_session.respond('more' if request.include_more else message,S.scene,p,RECOMMENDER,external_context=llm_context)
            if chat_session.occasion:S.occasion=chat_session.occasion;S.occasion_confirmed=True
            if chat_session.last_recommendation:p.recommendation=chat_session.last_recommendation;S.recommendation=chat_session.last_recommendation
            frame=LATEST_FRAME_JPEG
            context={'routing':route.as_dict(),'selected_person':asdict(p),'scene':asdict(S.scene),'occasion':asdict(S.occasion),'conversation_context':chat_session.context,'draft_recommendation':result['reply']}
            history=list(chat_session.history)
        reply,ai_generated,ai_note=AI_CHAT.complete(history,context,frame,result['reply']) if AI_CHAT else (result['reply'],False,'AI model unavailable')
        with LOCK:
            result['reply']=reply;result['ai_generated']=ai_generated;result['ai_note']=ai_note;result.update(route.as_dict());result['fashion_components']=list(S.recommendation.routes)
            if chat_session.history and chat_session.history[-1]['role']=='assistant':chat_session.history[-1]['content']=reply
            result.update(chat_payload(track_id))
        return result
    @app.post('/api/chat/reset')
    def reset_chat():
        with LOCK:
            track_id=S.selected_track_id
            if track_id is None:raise HTTPException(400,'Select a visible person first')
            CHATS[track_id]=Conversation(track_id=track_id)
            person=S.people.get(track_id)
            if person:person.recommendation=None
            S.occasion=make_occasion('smart-casual');S.occasion_confirmed=False;S.recommendation=RecommendationState('Waiting for a recommendation')
            return {'reset':True,**chat_payload(track_id)}
    return app

def parse_args():
    ap=argparse.ArgumentParser();ap.add_argument('--config',type=Path,default=Path('config/app.yaml'));ap.add_argument('--camera',required=True);ap.add_argument('--bridge-url')
    ap.add_argument('--width',type=int,default=1280);ap.add_argument('--height',type=int,default=720);ap.add_argument('--fps',type=int,default=30);ap.add_argument('--confidence',type=float,default=.52)
    ap.add_argument('--selected-track',type=int);ap.add_argument('--occasion',default='smart-casual');ap.add_argument('--occasion-description');ap.add_argument('--show-focus-zone',action='store_true');ap.add_argument('--enable-face-analysis',action='store_true')
    ap.add_argument('--scene-interval',type=float,default=5);ap.add_argument('--person-analysis-ttl',type=float,default=12);ap.add_argument('--recommendation-ttl',type=float,default=5);ap.add_argument('--max-vlm-pending',type=int,default=1);ap.add_argument('--port',type=int,default=8012);ap.add_argument('--speechmatics-key-file',type=Path,default=Path('config/speechmatics.key'))
    return ap.parse_args()

def main():
    global ARGS,VLM,FACE,RECOMMENDER,AI_CHAT
    ARGS=parse_args();settings=load_settings(ARGS.config);source=camera_to_rtsp(ARGS.camera,ARGS.bridge_url);validate_live_source(source)
    if ARGS.speechmatics_key_file.exists():
        import os
        os.environ.setdefault('SPEECHMATICS_API_KEY',ARGS.speechmatics_key_file.read_text().strip())
    SPEECH.voice=settings.speech_voice;SPEECH.timeout_seconds=min(settings.speech_timeout,25.)
    AI_CHAT=FashionChatModel(settings.vlm_url,settings.vlm_model)
    S.selected_track_id=ARGS.selected_track;S.occasion=make_occasion(ARGS.occasion,ARGS.occasion_description);RECOMMENDER=RecommendationEngine(ARGS.recommendation_ttl)
    raw=detector.load_app_config(ARGS.config); source_type,source_codec=neat_source_transport(source); cfg=replace(raw,source_url=source,source_type=source_type,source_codec=source_codec,source_fps=ARGS.fps,min_score=ARGS.confidence,max_detections=100,save_dir='runtime_frames')
    detector.load_runtime_dependencies();detector.send_metadata=publish;runtime=detector.build_pipeline(cfg)
    FACE=LiveRetinaFace(settings.face_model) if ARGS.enable_face_analysis else None;VLM=VlmScheduler(settings.vlm_url,settings.vlm_model,ARGS.max_vlm_pending)
    viewer=f'https://{settings.insight_host}:8081/static/viewer.html?mode=light&src=0&max_channels=4';server=uvicorn.Server(uvicorn.Config(web(viewer),host='0.0.0.0',port=ARGS.port,log_level='info'));threading.Thread(target=server.run,daemon=True).start()
    failures=0;last_failure=0.
    try:
        while True:
            try:return detector.run_pipeline(runtime,cfg)
            except Exception as exc:
                if not detector.recoverable_stream_error(exc):raise
                now=time.monotonic();failures=1 if now-last_failure>30 else failures+1;last_failure=now
                delay=min(8.,.5*(2**min(failures-1,4)))
                print(f'[stream] {exc}\n[stream] recovery attempt {failures} in {delay:.1f}s',flush=True);S.status='reconnecting';runtime.run.close();time.sleep(delay)
                runtime=detector.build_pipeline(cfg)
    finally:server.should_exit=True;VLM.close();FACE.close() if FACE else None;runtime.run.close()

if __name__=='__main__':raise SystemExit(main())

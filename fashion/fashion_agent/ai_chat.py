from __future__ import annotations

import base64
import json
import re
import threading
from urllib import request


CONTEXT_PROMPT = """Extract clothing-recommendation context from the user message. Return one JSON object only with these optional keys: occasion, venues, environment, climate, culture, dress_code, style_preferences, colors, avoid, practical_constraints. Use short strings and arrays. The USER MESSAGE is authoritative: replace any conflicting prior occasion, culture, dress code, venue, colors, or style instead of copying it. Correct obvious spelling mistakes. Do not recommend garments and do not infer identity or sensitive traits."""


SYSTEM_PROMPT = """You are a concise conversational fashion stylist. Answer only fashion, outfit, occasion, and visible-environment questions about the selected tracked person. Use the supplied live-frame image and structured context. Personalize using visible garment type, garment fit, silhouette, layering, patterns, colors, accessories, and current clothing style. Assess clothing only—never infer fit from the body, identify the person, or infer face traits, mood, skin tone, or sensitive attributes. Distinguish visible observations from user-provided context. For a recommendation, derive appropriate garments dynamically from every supplied criterion, especially culture, dress code, venue, climate, and explicit style preferences. Never replace an explicit cultural or traditional-wear request with generic Western formalwear. Return exactly two actionable suggestions ranked most important first. Put each on its own line using exactly "1. ..." and "2. ..."; do not prefix the numbers with bullets and never add a third recommendation. Directly answer whether the outfit suits the situation and preserve compatible parts of the current style. Ask one short clarifying question only when essential. Never repeat a sentence. Use plain text and no more than 100 words."""


class FashionChatModel:
    def __init__(self,url,model,timeout=18):
        self.url,self.model,self.timeout=url,model,timeout
        self.lock=threading.Lock()

    def complete(self,history,context,frame_jpeg,draft):
        if not self.lock.acquire(blocking=False):
            return draft,False,"AI stylist is busy; used the local recommendation."
        try:
            question=history[-2]["content"] if len(history)>=2 and history[-2].get("role")=="user" else "Give fashion advice for the selected person."
            content=[{"type":"text","text":"USER QUESTION:\n"+question+"\n\nCURRENT CONTEXT:\n"+json.dumps(context,default=str)}]
            if frame_jpeg:
                image="data:image/jpeg;base64,"+base64.b64encode(frame_jpeg).decode()
                content.append({"type":"image_url","image_url":{"url":image}})
            messages=[{"role":"system","content":SYSTEM_PROMPT}]
            messages.extend(history[-8:-2])
            messages.append({"role":"user","content":content})
            body={"model":self.model,"messages":messages,"max_tokens":140,"temperature":0.3,"stream":False}
            req=request.Request(self.url+"/v1/chat/completions",data=json.dumps(body).encode(),headers={"Content-Type":"application/json"})
            with request.urlopen(req,timeout=self.timeout) as response:
                text=self.clean(json.loads(response.read())["choices"][0]["message"]["content"])
            if text and self.has_exactly_two_priorities(text):
                return text,True,None
            return draft,False,"AI response did not follow the two-priority format; used the ranked local recommendation."
        except Exception as exc:
            return draft,False,f"AI fallback: {type(exc).__name__}"
        finally:
            self.lock.release()

    def parse_context(self, message, previous=None):
        if not self.lock.acquire(blocking=False): return {}
        try:
            content = CONTEXT_PROMPT + "\nPREVIOUS CONTEXT:\n" + json.dumps(previous or {}) + "\nUSER MESSAGE:\n" + message
            body = {"model":self.model,"messages":[{"role":"user","content":content}],"max_tokens":180,"temperature":0,"stream":False}
            req = request.Request(self.url+"/v1/chat/completions",data=json.dumps(body).encode(),headers={"Content-Type":"application/json"})
            with request.urlopen(req,timeout=min(self.timeout,8)) as response:
                raw = json.loads(response.read())["choices"][0]["message"]["content"]
            return self.extract_context_json(raw)
        except Exception:
            return {}
        finally:
            self.lock.release()

    @staticmethod
    def extract_context_json(text):
        match = re.search(r"\{.*\}", text, re.S)
        if not match: return {}
        try: value = json.loads(match.group(0))
        except (TypeError, ValueError): return {}
        if not isinstance(value, dict): return {}
        allowed = {"occasion","venues","environment","climate","culture","dress_code","style_preferences","colors","avoid","practical_constraints"}
        value = {key:item for key,item in value.items() if key in allowed and item not in (None, "", [])}
        for key in ("venues","style_preferences","colors","avoid","practical_constraints"):
            item = value.get(key)
            if isinstance(item, str): value[key] = [part.strip() for part in item.split(",") if part.strip()]
            elif item is not None and not isinstance(item, list): value[key] = [str(item)]
        return value

    @staticmethod
    def clean(text):
        chunks=re.split(r"(?<!\d)(?<=[.!?])\s+|\n+",text.strip())
        seen=set();kept=[]
        for chunk in chunks:
            normalized=re.sub(r"\W+"," ",chunk.lower()).strip()
            if not normalized or normalized in seen:continue
            seen.add(normalized);kept.append(chunk.strip())
        result="\n".join(kept).strip()
        words=list(re.finditer(r"\S+",result))
        return result if len(words)<=100 else result[:words[99].end()].strip()

    @staticmethod
    def has_exactly_two_priorities(text):
        numbers=re.findall(r"(?m)^([1-9])\.\s+\S",text)
        return numbers == ["1","2"]

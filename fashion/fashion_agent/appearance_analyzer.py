from __future__ import annotations
import cv2, numpy as np

def color_name(bgr) -> str:
    if bgr.size == 0:return "unknown"
    h,s,v=map(float,np.median(cv2.cvtColor(bgr,cv2.COLOR_BGR2HSV).reshape(-1,3),axis=0))
    if v<50:return "black"
    if s<28:return "white" if v>205 else "gray"
    if h<10 or h>170:return "red"
    if h<25:return "brown" if v<145 else "orange"
    if h<38:return "yellow"
    if h<88:return "green"
    if h<132:return "blue"
    if h<160:return "purple"
    return "pink"

def analyze_visible_outfit(person_bgr) -> dict:
    h,w=person_bgr.shape[:2]
    upper=color_name(person_bgr[h//5:h//2,:]); lower=color_name(person_bgr[h//2:4*h//5,:])
    return {
        "upper_body":f"{upper} visible top",
        "lower_body":f"{lower} visible lower garment",
        "outerwear":"unknown",
        "footwear":"not visible",
        "dominant_colors":[upper,lower],
        "accessories":[],
        "patterns":[],
        "layers":[],
        "garment_fit":"unknown",
        "silhouette":"unknown",
        "current_style":"unknown",
        "style_confidence":0.0,
        "confidence":0.55,
    }

def crop_with_context(frame,bbox,padding=.20):
    x1,y1,x2,y2=bbox; p=int(max(x2-x1,y2-y1)*padding); h,w=frame.shape[:2]
    return frame[max(0,y1-p):min(h,y2+p),max(0,x1-p):min(w,x2+p)]

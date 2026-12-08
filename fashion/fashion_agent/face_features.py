from __future__ import annotations
import numpy as np
from .state import FaceStyleContext

def visible_face_context(face_bgr, landmarks, confidence: float) -> FaceStyleContext:
    pose = "frontal"
    if landmarks and "nose" in landmarks and "left_eye" in landmarks and "right_eye" in landmarks:
        lx=landmarks["left_eye"][0]; rx=landmarks["right_eye"][0]; nx=landmarks["nose"][0]
        ratio=(nx-lx)/max(1,rx-lx); pose="turned-right" if ratio<.35 else "turned-left" if ratio>.65 else "frontal"
    colors=[]
    if getattr(face_bgr,"size",0):
        b,g,r=np.median(face_bgr.reshape(-1,3),axis=0); colors=["warm" if r>b*1.1 else "cool" if b>r*1.1 else "neutral"]
    return FaceStyleContext(True,pose,None,None,None,None,[],colors,float(confidence))

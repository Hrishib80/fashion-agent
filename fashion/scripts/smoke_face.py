#!/usr/bin/env python3
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fashion_agent.face_detector import LiveRetinaFace
runner=LiveRetinaFace('models/retinaface_mobilenet25_mod_0_mpk.tar.gz')
try:
    result=runner.detect(np.zeros((480,640,3),dtype=np.uint8))
    print(f'RETINAFACE_MLA_OK detections={len(result)}')
finally:
    runner.close()

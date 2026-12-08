import json

def send_metadata(runtime,sample,objects,context):
    payload={'objects':objects,'context':context}
    runtime.metadata_sender.send_metadata('object-detection',json.dumps(payload,separators=(',',':')),int(sample.pts_ns//1_000_000),str(sample.frame_id))

def insight_objects(people,selected_id):
    p=people.get(selected_id)
    if p is None:return []
    x1,y1,x2,y2=p.bbox
    ready=' • recommendation ready' if p.recommendation and p.recommendation.timestamp else ''
    label=f'SELECTED person_{p.track_id} • {p.confidence:.0%}{ready}'
    return [{'id':f'person_{p.track_id}','label':label,'confidence':p.confidence,'bbox':[x1,y1,x2-x1,y2-y1]}]

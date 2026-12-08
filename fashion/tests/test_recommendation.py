import fashion_agent.main as main_module
from fashion_agent.recommendation import RecommendationEngine
from fashion_agent.main import S,as_string_list,person_at,select_track
from fashion_agent.state import OccasionState,PersonState,SceneState

def test_recommendation_cache_and_occasion():
    e=RecommendationEngine(20);p=PersonState(2,(0,0,20,40),.8,0,clothing_context={'dominant_colors':['blue'],'current_style':'casual'})
    a=e.generate(SceneState(),OccasionState('interview','business'),p);b=e.generate(SceneState(),OccasionState('interview','business'),p)
    assert len(a.priorities) >= 3 and a.priorities[0].startswith('Occasion criteria:')
    assert a is b and 'business dress level' in a.text

def test_recommendations_are_cached_per_person():
    e=RecommendationEngine(20)
    first=PersonState(1,(0,0,20,40),.8,0,clothing_context={'dominant_colors':['blue']})
    second=PersonState(2,(0,0,20,40),.8,0,clothing_context={'dominant_colors':['blue']})
    assert e.generate(SceneState(),OccasionState(),first) is not e.generate(SceneState(),OccasionState(),second)

def test_recommendation_uses_visible_garment_style_and_fit():
    person=PersonState(3,(0,0,20,40),.9,0,clothing_context={
        'dominant_colors':['black'],
        'current_style':'streetwear',
        'garment_fit':'oversized',
        'silhouette':'layered',
        'patterns':['graphic'],
        'layers':['hoodie'],
    })
    result=RecommendationEngine().generate(SceneState(),OccasionState('party','smart-casual'),person)
    joined=' '.join(result.priorities)
    assert 'streetwear, oversized fit, layered silhouette' in joined
    assert 'graphic' in joined
    assert 'hoodie' in joined

def test_recommendation_engine_keeps_cultural_request_as_generic_criteria():
    occasion=OccasionState("wedding","formal","wedding, rooftop, beach",context={"venue":"rooftop","venues":["rooftop","beach"],"culture":"Indian","style_preferences":["ethnic"],"original_request":"Indian wedding; ethnic wear"})
    result=RecommendationEngine().generate(SceneState(),occasion,None)
    joined=" ".join(result.priorities).lower()
    assert "indian cultural context" in joined
    assert "requested ethnic style" in joined
    assert "setting criteria" in joined
    assert all(term not in joined for term in ("kurta", "sherwani", "suit"))

def test_vlm_string_lists_are_normalized():
    assert as_string_list('navy, white') == ['navy','white']
    assert as_string_list(['navy','white']) == ['navy','white']

def test_cursor_selects_smallest_overlapping_person():
    large=PersonState(1,(0,0,100,100),.8,0)
    small=PersonState(2,(25,25,75,75),.9,0)
    people={1:large,2:small}
    assert person_at(people,50,50).track_id == 2
    assert person_at(people,110,110) is None

def test_person_sessions_restore_history_and_context_without_cross_contamination(monkeypatch):
    people={1:PersonState(1,(0,0,20,40),.9,0),2:PersonState(2,(20,0,40,40),.9,0)}
    monkeypatch.setattr(main_module,"CHATS",{})
    monkeypatch.setattr(S,"people",people);monkeypatch.setattr(S,"selected_track_id",None)
    select_track(1);first=main_module.chat_for(1);first.history=[{"role":"user","content":"Indian wedding"}];first.context={"culture":"Indian"}
    select_track(2);second=main_module.chat_for(2)
    assert second.history == [] and second.context == {}
    second.history=[{"role":"user","content":"Business interview"}];second.context={"occasion":"interview"}
    select_track(1);payload=main_module.chat_payload(1)
    assert payload["history"] == [{"role":"user","content":"Indian wedding"}]
    assert payload["context"] == {"culture":"Indian"}
    assert "interview" not in str(payload)


def test_reselecting_same_person_preserves_active_session(monkeypatch):
    people={
        1:PersonState(1,(0,0,20,40),.9,0),
        2:PersonState(2,(20,0,40,40),.9,0),
    }
    monkeypatch.setattr(S,'people',people)
    monkeypatch.setattr(S,'selected_track_id',1)
    monkeypatch.setattr(S,'occasion_confirmed',True)
    assert select_track(1) is False
    assert S.occasion_confirmed is True
    assert select_track(2) is True
    assert S.occasion_confirmed is False
    assert people[2].selected is True

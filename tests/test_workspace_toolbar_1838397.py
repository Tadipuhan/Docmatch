from docmatch_app.ui.template_studio.canvas_tools import tool_policy

def test_context_policy():
    for mode in ('Annotation','Layout'):
        p=tool_policy(mode,True,True,True)
        assert p['zoom_in']==(True,True) and p['draw']==(False,False)
    p=tool_policy('Extraction',True,True,False)
    assert p['draw']==(True,True) and p['delete']==(True,False)
    assert all(not enabled for _,enabled in tool_policy('Extraction',False,True,True).values())

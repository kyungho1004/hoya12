"""Offline widget contract checks; not a Streamlit browser test."""
import ast, unittest
from pathlib import Path
from contextlib import nullcontext
from clinical_integration import HISTORY_FIELDS
class Fake:
    def __init__(self): self.session_state={}; self.widgets={}
    def caption(self,*a,**k): pass
    def expander(self,*a,**k): return nullcontext()
    def selectbox(self,label,options,**kw):
        key=kw['key']; assert key not in self.widgets; self.widgets[key]=(options,kw)
        return self.session_state.setdefault(key,None)
    def checkbox(self,label,**kw):
        key=kw['key']; assert key not in self.widgets; self.widgets[key]=(None,kw)
        return self.session_state.setdefault(key,False)
class QA(unittest.TestCase):
    def setUp(self):
        self.st=Fake(); tree=ast.parse(Path('app.py').read_text()); names={'_sync_mirrored_field','_shared_select','_render_clinical_history','_shared_checkbox','_render_shared_symptoms'}
        self.ns={'st':self.st,'wkey':lambda x:'p:'+x}; exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names],type_ignores=[]),'app.py','exec'),self.ns)
    def test_conditional(self):
        self.st.session_state.update({'p:hx_trauma':'없음','p:hx_surgery':'없음','p:hx_major_trauma':'있음'})
        self.ns['_render_clinical_history'](); self.assertNotIn('p:hx_surgery_time',self.st.widgets); self.assertIsNone(self.st.session_state['p:hx_major_trauma']); self.assertIn(None,self.st.widgets['p:hx_surgery'][0]); self.assertIn('없음',self.st.widgets['p:hx_surgery'][0])
    def test_mirror(self):
        self.st.session_state['p:hx_trauma']='있음'; self.ns['_render_clinical_history'](); self.ns['_render_clinical_history']('vitals'); key='p:hx_mechanism_vitals_mirror'; opts,kw=self.st.widgets[key]; self.assertIn('무거운 물건 들기',opts); self.st.session_state[key]='무거운 물건 들기'; kw['on_change'](*kw['args']); self.assertEqual(self.st.session_state['p:hx_mechanism'],'무거운 물건 들기')
    def test_symptom_mirror(self):
        self.ns['_shared_checkbox']('sym_chest','chest','home'); self.ns['_shared_checkbox']('sym_chest','chest','vitals'); key='p:sym_chest_vitals_mirror'; self.st.session_state[key]=True; kw=self.st.widgets[key][1]; kw['on_change'](*kw['args']); self.assertTrue(self.st.session_state['p:sym_chest'])
if __name__=='__main__': unittest.main()

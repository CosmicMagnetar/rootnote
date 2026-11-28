import base64, os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import history
from reports import junit_xml
from server import Handler

class OpsTests(unittest.TestCase):
    def test_history_bounded(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(history, 'DB_PATH', Path(temp)/'h.db'),patch.dict(os.environ, {'ROOTNOTE_HISTORY_LIMIT':'2'}):
                for i in range(3):history.save({'source':'demo','identity':f'anon-{i}','flags':{'a':True}})
                rows=history.list_history()
                self.assertEqual(len(rows),2)
                self.assertEqual(history.get_capture(rows[0]['id'])['identity'],'anon-2')
    def test_junit_valid(self):
        from xml.etree import ElementTree as ET
        xml=junit_xml({'status':'verified_in_test_space','trials':[{'stable':True,'result':'FAIL','changes':['x']}]})
        root=ET.fromstring(xml)
        self.assertEqual(root.attrib['tests'],'1')
        self.assertEqual(root.find('testcase/system-out').text,'Observed: FAIL; changed flags: x')
    def test_junit_inconclusive_fails_ci(self):
        from xml.etree import ElementTree as ET
        root=ET.fromstring(junit_xml({'status':'inconclusive','trials':[{'stable':False,'result':'INCONCLUSIVE','changes':[]}]}))
        self.assertEqual(root.attrib['failures'],'1')
        self.assertEqual(root.attrib['errors'],'1')
    def test_basic_auth(self):
        request=Handler.__new__(Handler)
        with patch.dict(os.environ, {'ROOTNOTE_ACCESS_PASSWORD':'private123'}):
            request.headers={'Authorization':'Basic '+base64.b64encode(b'user:private123').decode()}
            self.assertTrue(request.auth_ok())
            request.headers={'Authorization':'Basic '+base64.b64encode(b'user:wrong').decode()}
            self.assertFalse(request.auth_ok())
    def test_auth_unset_only_local_is_safe(self):
        request=Handler.__new__(Handler);request.headers={}
        with patch.dict(os.environ, {'ROOTNOTE_ACCESS_PASSWORD':''}):self.assertTrue(request.auth_ok())

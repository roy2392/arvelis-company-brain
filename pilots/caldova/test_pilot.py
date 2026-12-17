import json, unittest
from unittest.mock import Mock, patch
from pilot.answer import answer, resolve, get_scope
from pilot.model import generate, HERE, DATES, TABLES
from pilot.fabric import LH
from pilot.semantic import check_model, SNAPSHOT


class PilotTests(unittest.TestCase):
    def setUp(self):
        self.data=generate()
        self.scope=get_scope('A',False)

    def test_deployed_results_match_replay(self):
        for key in 'AB':
            expected=json.loads((HERE/'evidence'/f'answer-{key}.json').read_text())
            actual=answer(key)
            self.assertEqual(expected.pop('readMode'),'live KQL + Fabric IQ definition + OneLake version 0')
            actual.pop('readMode')
            self.assertEqual(json.loads(json.dumps(actual)),expected)

    def test_source_preservation(self):
        original=[h for h in self.data['usage_daily'] if h['Origin']=='ArvelisSynthetic']
        self.assertEqual(len(original),175)
        self.assertEqual(len(self.data['usage_daily']),2250)
        self.assertEqual(DATES[0],'2026-08-07')
        self.assertEqual(DATES[-1],'2026-11-04')

    def test_scope_replay_and_negative_probes(self):
        ids=lambda p:{r['RecordKey'] for r in get_scope(p,False) if r['Kind']=='account'}
        for p in 'AB':
            self.assertEqual(ids(p),{r['AccountId'] for r in self.data['accounts']
                                      if r['Region']=='EMEA' and r['OwnerId']==p})
        self.assertFalse(ids('A') & ids('B'))
        self.assertEqual(json.loads((HERE/'evidence'/'scope-X.json').read_text()),[])

    def test_revocation_between_reads(self):
        with patch('pilot.answer.check_model',return_value=check_model()), patch('pilot.answer.get_scope',side_effect=[self.scope,[]]), \
             patch('pilot.answer.token'),patch('pilot.answer.read_table',side_effect=lambda t:self.data[t]):
            self.assertEqual(answer('A',True)['status'],'withheld')

    def test_unauthorized_route_and_unknown_principal(self):
        read=Mock()
        for persona,scope in [('X',self.scope),('A',self.scope[:-1]),('A',[])]:
            result=resolve(persona,scope,read)
            self.assertEqual(result['status'],'withheld')
            self.assertFalse({'rows','exposed','routes'} & result.keys())
        read.assert_not_called()

    def test_owner_mismatch(self):
        scope=self.scope+[dict(self.scope[0],RecordKey='acct-26')]
        self.assertEqual(resolve('A',scope,lambda names:self.data)['status'],'withheld')

    def test_gap_does_not_become_zero(self):
        self.data['usage_daily']=[r for r in self.data['usage_daily']
            if not (r['AccountId']=='acct-31' and r['DayIso']==DATES[14])]
        self.assertNotIn('exposed',resolve('A',self.scope,lambda names:self.data))

    def test_semantic_envelope(self):
        import base64
        parts={r['path']:base64.b64decode(r['payload']).decode() for r in
               json.loads((HERE/'create.json').read_text())['definition']['parts']}
        self.assertIn(LH,parts['expressions.tmdl'])
        for t,e in TABLES.items():
            self.assertIn('backingTable: '+t,parts['entities/'+e+'.tmdl'])
            self.assertIn('entityName: '+t,parts['tables/'+t+'.tmdl'])
        self.assertEqual(parts['entityRelationships.tmdl'].count('entityRelationship '),5)

    def test_live_definition_drift_withholds_before_data(self):
        import base64
        for path in ['expressions.tmdl', 'tables/contracts.tmdl', 'rules/SimulatedAccess.tmdl',
                     'entityRelationships.tmdl', 'entities/CustomerAccount.tmdl']:
            snapshot=json.loads(SNAPSHOT.read_text())
            part=next(p for p in snapshot['definition']['parts'] if p['path']==path)
            part['payload']=base64.b64encode(b'changed').decode()
            loader=Mock()
            with patch('pilot.semantic.ontology_readback',return_value=snapshot):
                result=resolve('A',self.scope,loader,live=True)
            self.assertEqual(result['status'],'withheld')
            self.assertNotIn('rows',result)
            loader.assert_not_called()

    def test_no_offline_fallback_on_failure(self):
        loader=Mock()
        with patch('pilot.semantic.ontology_readback',side_effect=TimeoutError):
            self.assertEqual(resolve('B',get_scope('B',False),loader,live=True)['status'],'withheld')
        loader.assert_not_called()

    def test_missing_owner_withholds(self):
        self.data['owners']=[]
        self.assertEqual(resolve('A',self.scope,lambda names:self.data)['status'],'withheld')

    def test_saved_fabric_definition(self):
        model=check_model()
        self.assertEqual(len(model['bindings']),8)
        self.assertEqual(len(model['joins']),5)
        self.assertEqual(model['rules'],['RenewalEvidence','SimulatedAccess','SourceRouting'])
        self.assertEqual(model['sha256'],json.loads((HERE/'evidence'/'bindings.json').read_text())['sha256'])

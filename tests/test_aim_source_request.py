"""Original source survives publication and cannot be replaced by interpretation."""
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from aim_quality.source_request import (MAX_RECORD_BYTES, MAX_TEXT_CHARS, bind_context,
                                       publish, read_context, read_record, validate_record)
from aim_quality.files import read_evidence


class SourceRequestTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.repo = Path(self.temporary.name)
        self.record = dict(version=1,
            request=dict(kind='user',threadId='actual-thread',messageId='user-2',
                         text='  Implementera alla sex. Behåll ångring.\r\n'),
            references=[dict(kind='assistant-proposal',threadId='actual-thread',messageId='proposal-1',
                             text='1. Bevara originalet.\n2. Återuppta utan falsk acceptans.\n')],
            decisiveOutcomes=[dict(id='OUT-ORIGINAL',text='Original text is retained.'),
                              dict(id='OUT-CONTINUE',text='Resume the selected work.')],
            nonGoals=['No fabricated human decision.'])
        self.stories = [dict(id='US-REQUEST',acceptanceCriteria=[dict(id='AC-RAW'),dict(id='AC-RESUME')])]
        self.mapping = {'OUT-ORIGINAL':['US-REQUEST/AC-RAW'],
                        'OUT-CONTINUE':['US-REQUEST/AC-RESUME']}

    def bind(self, ref=None, mapping=None, **extra):
        ref = publish(self.repo,self.record) if ref is None else ref
        def verify(reference):
            payload=read_evidence(self.repo,reference['path'])
            if hashlib.sha256(payload).hexdigest()!=reference['sha256']:
                raise ValueError('Original source request changed.')
            return reference
        return bind_context(self.repo,dict(sourceRequest=ref,
            outcomeCriteria=self.mapping if mapping is None else mapping,**extra),self.stories,
            bind_reference=verify,read_reference=lambda r:read_evidence(self.repo,r['path']))

    def test_published_source_and_bound_consumer_retain_actual_antecedent(self):
        (self.repo/'.aim').mkdir()
        ledger=self.repo/'.aim/product-backlog.json';ledger.write_bytes(b'actual unrelated ledger bytes\n')
        original=copy.deepcopy(self.record);ref=publish(self.repo,self.record)
        first=(self.repo/ref['path']).read_bytes();stamp=(self.repo/ref['path']).stat().st_mtime_ns
        self.assertEqual(publish(self.repo,self.record),ref)
        self.assertEqual((self.repo/ref['path']).stat().st_mtime_ns,stamp)
        self.assertEqual(hashlib.sha256(first).hexdigest(),ref['sha256'])
        self.assertEqual(ledger.read_bytes(),b'actual unrelated ledger bytes\n')
        context=self.bind(ref);restored=read_context(self.repo,dict(requestContext=context,stories=self.stories))
        self.assertEqual(restored,original)
        self.assertEqual(restored['request']['text'].encode(),original['request']['text'].encode())
        self.assertEqual(restored['references'][0]['text'],original['references'][0]['text'])
        self.assertEqual(self.record,original)
        self.assertNotIn('text',context)
        self.assertNotIn('authority',context)
        self.assertEqual(sorted(p.name for p in (self.repo/'.aim').iterdir()),
                         sorted(['product-backlog.json',Path(ref['path']).name]))

    def test_changed_original_creates_new_version_without_rewriting_old(self):
        first=publish(self.repo,self.record);old=(self.repo/first['path']).read_bytes()
        self.record['request']['text']+='And preserve the original resource limit.'
        second=publish(self.repo,self.record)
        self.assertNotEqual(first,second)
        self.assertEqual((self.repo/first['path']).read_bytes(),old)
        self.assertEqual(self.bind(second)['decisiveOutcomes'],self.record['decisiveOutcomes'])

    def test_public_reader_requires_actual_structured_original_despite_correct_hash(self):
        ref=publish(self.repo,self.record)
        self.assertEqual(read_record(self.repo,ref),self.record)
        self.assertEqual(read_record(self.repo,ref,lambda r:read_evidence(self.repo,r['path'])),self.record)
        for payload in [b'Owner approved the next stage.',b'{}',b'[]',
                        b'{"version":1,"text":"Implement all six"}']:
            sha=hashlib.sha256(payload).hexdigest()
            opaque=dict(path='.aim/request-'+sha+'.json',sha256=sha)
            (self.repo/opaque['path']).write_bytes(payload)
            with self.subTest(payload=payload),self.assertRaises(ValueError):
                read_record(self.repo,opaque)
            with self.subTest(callback=payload),self.assertRaises(ValueError):
                read_record(self.repo,opaque,lambda r:payload)

    def test_interpretation_cannot_hide_missing_outcome_or_unmapped_criterion(self):
        ref=publish(self.repo,self.record)
        invalid=[{'OUT-ORIGINAL':['US-REQUEST/AC-RAW']},
                 {**self.mapping,'OUT-EXTRA':['US-REQUEST/AC-RAW']},
                 {**self.mapping,'OUT-CONTINUE':[]},
                 {**self.mapping,'OUT-CONTINUE':['US-FOREIGN/AC-RESUME']},
                 {**self.mapping,'OUT-CONTINUE':['US-REQUEST/AC-RAW']},
                 {**self.mapping,'OUT-CONTINUE':['US-REQUEST/AC-RESUME','US-REQUEST/AC-RESUME']}]
        for mapping in invalid:
            with self.subTest(mapping=mapping),self.assertRaises(ValueError):
                self.bind(ref,mapping)
        # A criterion may legitimately contribute to several original outcomes.
        overlap={**self.mapping,'OUT-CONTINUE':['US-REQUEST/AC-RAW','US-REQUEST/AC-RESUME']}
        self.assertEqual(self.bind(ref,overlap)['outcomeCriteria'],overlap)

    def test_raw_source_and_stored_interpretation_tampering_reject_at_consumer(self):
        ref=publish(self.repo,self.record);context=self.bind(ref)
        (self.repo/ref['path']).write_bytes((self.repo/ref['path']).read_bytes()+b' ')
        with self.assertRaisesRegex(ValueError,'changed'):
            read_context(self.repo,dict(requestContext=context,stories=self.stories))
        with self.assertRaisesRegex(ValueError,'changed'):
            self.bind(ref)
        # A callback's payload is independently hash-bound too.
        with self.assertRaisesRegex(ValueError,'changed'):
            read_context(self.repo,dict(requestContext=context,stories=self.stories),lambda ref:b'{}')
        (self.repo/ref['path']).unlink();publish(self.repo,self.record)
        altered=copy.deepcopy(context);altered['decisiveOutcomes'][0]['text']='A convenient weaker interpretation.'
        with self.assertRaisesRegex(ValueError,'decisive outcomes changed'):
            read_context(self.repo,dict(requestContext=altered,stories=self.stories))

    def test_provenance_schema_rejects_nonuser_original_and_duplicate_message_identity(self):
        changes=[dict(kind='assistant-proposal'),dict(kind=['user']),dict(threadId=' bad '),
                 dict(messageId='x\nunsafe'),dict(text='   ')]
        for change in changes:
            record=copy.deepcopy(self.record);record['request'].update(change)
            with self.subTest(change=change),self.assertRaises(ValueError):validate_record(record)
        duplicate=copy.deepcopy(self.record);duplicate['references'][0]['messageId']='user-2'
        with self.assertRaisesRegex(ValueError,'message identity'):validate_record(duplicate)
        invalid=copy.deepcopy(self.record);invalid['references'][0]['kind']='system-instruction'
        with self.assertRaises(ValueError):validate_record(invalid)

    def test_duplicate_outcomes_and_invalid_versions_do_not_publish(self):
        for version in [True,2,'1']:
            with self.subTest(version=version),self.assertRaises(ValueError):
                publish(self.repo,{**self.record,'version':version})
        repeated=copy.deepcopy(self.record);repeated['decisiveOutcomes'].append(copy.deepcopy(repeated['decisiveOutcomes'][0]))
        with self.assertRaisesRegex(ValueError,'Duplicate decisive'):publish(self.repo,repeated)
        self.assertFalse((self.repo/'.aim').exists())

    def test_publication_rejects_existing_changed_artifact_and_existing_link(self):
        ref=publish(self.repo,self.record);target=self.repo/ref['path'];original=target.read_bytes()
        target.write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError,'changed'):publish(self.repo,self.record)
        self.assertEqual(target.read_bytes(),b'{}')
        target.unlink();outside=self.repo/'outside.json';outside.write_bytes(original);target.symlink_to(outside)
        with self.assertRaises((OSError,ValueError)):publish(self.repo,self.record)
        self.assertTrue(target.is_symlink());self.assertEqual(outside.read_bytes(),original)
        self.assertFalse(any(p.name.startswith('.request-') for p in target.parent.iterdir()))

    def test_publication_rejects_linked_aim_directory_before_external_write(self):
        with tempfile.TemporaryDirectory() as external:
            target=Path(external);(self.repo/'.aim').symlink_to(target,target_is_directory=True)
            with self.assertRaises((OSError,ValueError)):publish(self.repo,self.record)
            self.assertEqual(list(target.iterdir()),[])

    def test_bounded_input_rejects_before_any_publication(self):
        record=copy.deepcopy(self.record);record['request']['text']='x'*(MAX_TEXT_CHARS+1)
        with self.assertRaises(ValueError):publish(self.repo,record)
        record=copy.deepcopy(self.record);record['references']=[dict(kind='context',threadId='thread',
            messageId='m'+str(i),text='x'*MAX_TEXT_CHARS) for i in range(5)]
        with self.assertRaisesRegex(ValueError,'bounded record size'):publish(self.repo,record)
        self.assertFalse((self.repo/'.aim').exists())

    def test_reference_path_and_json_duplicates_cannot_retarget_original(self):
        ref=publish(self.repo,self.record)
        for path in ['/absolute.json','../escape.json','.aim/draft.json']:
            with self.subTest(path=path),self.assertRaisesRegex(ValueError,'publication path'):
                self.bind({**ref,'path':path})
        payload=b'{"version":1,"version":1}'
        sha=hashlib.sha256(payload).hexdigest();bad=dict(path='.aim/request-'+sha+'.json',sha256=sha)
        (self.repo/bad['path']).write_bytes(payload)
        with self.assertRaisesRegex(ValueError,'duplicate JSON'):
            self.bind(bad)

    def test_legacy_delivery_remains_without_new_provenance_and_copies_are_isolated(self):
        self.assertIsNone(read_context(self.repo,dict(stories=self.stories)))
        reference=publish(self.repo,self.record);context=self.bind(reference)
        source=read_context(self.repo,dict(requestContext=context,stories=self.stories))
        source['request']['text']='changed only in returned object'
        self.assertEqual(read_context(self.repo,dict(requestContext=context,stories=self.stories)),self.record)
        with self.assertRaisesRegex(ValueError,'binder cannot substitute'):
            bind_context(self.repo,dict(sourceRequest=reference,outcomeCriteria=self.mapping),self.stories,
                bind_reference=lambda ref:{**ref,'sha256':'0'*64},
                read_reference=lambda ref:read_evidence(self.repo,ref['path']))


if __name__ == '__main__':
    unittest.main()

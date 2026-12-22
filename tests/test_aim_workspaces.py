"""Run the public orchestrator and Story commands against the same Git target."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

import test_aim_parallel_stories as existing
from test_aim_isolation import git, init, write, ROOT


class Workspaces(unittest.TestCase):
    for member in ('cli','capability','call','evidence','invoke','delivery','decision','plan','start'):
        locals()[member] = getattr(existing.ParallelStories, member)

    def setUp(self):
        existing.ParallelStories.setUp(self)
        self.repo = self.repo.resolve()
        init(self.repo)
        self.plan('FOREST')
        self.call('activity', self.start('FOREST'))
        self.actor = dict(deliveryId='DI-FOREST',activityId='implement',attempt=1,
                          session='author-FOREST',coordinatorSession='coord-FOREST')
        self.check = [sys.executable, '-c', "assert open('trees.py').read() == 'trees'"]

    def run_cli(self, op, data=None, reject=None, token=None, check=None):
        args = [sys.executable, str(ROOT/'scripts/aim_orchestrate.py'), op,
                '--repo', str(self.repo), '--expected-sha256', token or self.token]
        if check:
            args += ['--check',*check]
        r = subprocess.run(args,input=json.dumps(data or self.actor),text=True,capture_output=True)
        if reject:
            self.assertNotEqual(r.returncode,0)
            self.assertRegex(r.stderr,reject)
        else:
            self.assertEqual(r.returncode,0,r.stderr)
            return json.loads(r.stdout)

    def test_integrate_then_checkpoint_and_retain_single_store(self):
        self.run_cli('prepare',dict(self.actor,session='other'),reject='session')
        self.run_cli('prepare',token='0'*64,reject='Stale')
        r = self.run_cli('prepare')
        worker = Path(r['path'])
        old = self.token
        self.assertEqual(self.run_cli('prepare')['path'],r['path'])
        self.assertEqual(len(self.run_cli('workspaces')['workspaces']),1)
        args = [sys.executable,str(self.cli),'--repo',str(worker),'import']
        attempt = subprocess.run(args,input='{}',text=True,capture_output=True)
        self.assertIn('authoritative',attempt.stderr)
        self.assertFalse((worker/'.aim').exists())
        write(worker,'trees.py','trees')
        core = dict(deliveryId='DI-FOREST',activityId='implement',attempt=1,sourcePaths=['trees.py'],
                    evidence=[self.evidence('FOREST','test')])
        self.call('core-checkpoint',core,reject='integrat')
        self.plan('DUEL')
        self.call('activity', self.start('DUEL'))
        self.run_cli('integrate',token=old,check=self.check,reject='Stale')
        self.run_cli('integrate',check=[sys.executable,'-c','exit(2)'],reject='check')
        self.assertFalse((self.repo/'trees.py').exists())
        result = self.run_cli('integrate',check=self.check)
        self.assertEqual(result['commit'],git(self.repo,'rev-parse','HEAD'))
        self.assertEqual(self.run_cli('integrate',check=self.check)['commit'],result['commit'])
        self.assertFalse(worker.exists())
        git(self.repo, 'update-index', '--assume-unchanged', 'trees.py')
        (self.repo/'trees.py').write_text('different')
        self.call('core-checkpoint',core,reject='changed')
        git(self.repo, 'update-index', '--no-assume-unchanged', 'trees.py')
        (self.repo/'trees.py').write_text('trees')
        self.call('core-checkpoint',core)
        self.assertIn(result['evidence'],self.delivery('FOREST')['coreCheckpoints'][0]['evidence'])
        self.assertEqual(self.delivery('DUEL')['activityReceipts'][0]['status'],'running')
        self.assertNotIn('coreCheckpoints',self.delivery('DUEL'))
        self.run_cli('prepare',reject='review')

    def test_stopped_writer_preserved_and_no_longer_eligible(self):
        r=self.run_cli('prepare')
        worker=Path(r['path'])
        write(worker,'trees.py','trees')
        self.call('activity',dict(deliveryId='DI-FOREST',activityId='implement',attempt=1,
                                  session='author-FOREST',status='failed',reason='writer stopped'))
        self.run_cli('integrate',check=self.check,reject='running')
        self.run_cli('cleanup',dict(key=r['key']),reject='retained')
        self.assertTrue(worker.exists())
        self.assertFalse((self.repo/'trees.py').exists())

    def test_unbindable_deletion_stays_in_worker(self):
        head = write(self.repo, 'trees.py', 'existing tree')
        worker = Path(self.run_cli('prepare')['path'])
        git(worker, 'rm', 'trees.py')
        git(worker, 'commit', '-qm', 'remove')
        self.run_cli('integrate', check=[sys.executable, '-c', 'pass'], reject='bind source')
        self.assertEqual(git(self.repo, 'rev-parse', 'HEAD'), head)
        self.assertEqual((self.repo/'trees.py').read_text(), 'existing tree')
        self.assertTrue(worker.exists())

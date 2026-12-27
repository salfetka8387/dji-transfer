"""Drive one iteration of the persistent worker without starting background jobs."""
import threading
import unittest
from unittest.mock import AsyncMock, Mock, patch
import desktop
from transfers import Engine, Stop


class EndTestLoop(Exception):
    pass


class WorkerTest(unittest.TestCase):
    def engine(self):
        engine = Mock()
        engine.active = None
        engine.lib.ready = True
        engine.deleting = False
        engine.lock = threading.Lock()
        engine.wake.wait.side_effect = [True, EndTestLoop()]
        engine.run = AsyncMock()
        engine.jobs = [dict(id='a',action='sync',state='queued')]
        return engine

    def once(self, engine):
        with patch('transfers.subprocess.Popen') as launch, self.assertRaises(EndTestLoop):
            Engine.loop(engine)
        if launch.called:
            launch.return_value.terminate.assert_called_once()
            launch.return_value.wait.assert_called_once()

    def test_job_finalization_and_errors(self):
        for result, status in [(None,'done'), (Stop(),'paused'), (ValueError('test failure'),'error'),
                               (desktop.Waiting('send',names=['a']),'waiting')]:
            with self.subTest(status=status):
                engine = self.engine()
                engine.run.side_effect = result
                self.once(engine)
                job = engine.jobs[0]
                self.assertIsNone(engine.active)
                self.assertEqual(job['state'],status)
                self.assertEqual(engine.cleanup.called,status=='done')
                self.assertEqual(engine.persist.call_count,2)
                if status=='waiting':
                    self.assertEqual(job['wait'],{'stage':'send','names':['a']})
                if status=='error':
                    self.assertEqual(engine.tg.error,'test failure')

    def test_pending_handoff_and_delete_block_new_sends(self):
        for deleting in [False,True]:
            engine = self.engine()
            engine.deleting = deleting
            if not deleting:
                engine.jobs[0].update(action='archive',transport='desktop')
                engine.jobs.append(dict(id='b',action='archive',state='waiting',outgoing={'pending':True}))
            self.once(engine)
            engine.run.assert_not_awaited()
            engine.cleanup.assert_not_called()
            self.assertEqual(engine.jobs[0]['state'],'queued')

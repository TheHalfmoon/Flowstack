"""Pure command-order checks. No external service, container or file is started."""
from unittest import TestCase
from unittest.mock import call, patch

from deploy import stage


class StageTests(TestCase):
    def test_ordinary_prepare_never_runs_offline_restore(self):
        with patch.object(stage, "django") as django:
            stage.prepare()
        self.assertEqual([c.args[0] for c in django.call_args_list], [
            "check", "makemigrations", "migrate", "check_journal", "collectstatic"])

    def test_failed_journal_check_prevents_publication(self):
        with patch.object(stage, "django", side_effect=[None, None, None, SystemExit]) as django:
            with self.assertRaises(SystemExit):
                stage.prepare()
        self.assertEqual(django.call_args_list[-1], call("check_journal"))

    def test_restore_is_explicitly_offline(self):
        with patch.object(stage.os, "umask"), patch.object(stage, "load_runtime"), \
                patch.object(stage, "django") as django:
            stage.launch("reconcile")
            django.assert_called_once_with("reconcile_erasures", "--offline")

    def test_worker_does_not_report_failed_ticks_as_healthy(self):
        with patch.object(stage.signal, "signal"), patch.object(stage, "HEARTBEAT") as heartbeat, \
                patch.object(stage, "django", side_effect=RuntimeError) as django:
            with self.assertRaises(RuntimeError):
                stage.worker()
            django.assert_called_once_with("tick")
            heartbeat.touch.assert_not_called()

    def test_closed_journal_stops_web_and_worker(self):
        for mode in ("web", "worker"):
            with patch.object(stage.os, "umask"), patch.object(stage, "load_runtime"), \
                    patch.object(stage, "django", side_effect=SystemExit) as django, \
                    patch.object(stage.os, "execvp") as launch, patch.object(stage, "worker") as worker:
                with self.assertRaises(SystemExit):
                    stage.launch(mode)
                django.assert_called_once_with("check_journal")
                launch.assert_not_called()
                worker.assert_not_called()

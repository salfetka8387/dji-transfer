"""Synthetic account responses only. No Telegram connection is ever made."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import cloud


class AccountTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.account = cloud.Cloud(SimpleNamespace(base=Path(folder.name)))
        self.client = Mock(connect=AsyncMock(), disconnect=AsyncMock(), send_code_request=AsyncMock(
            return_value=SimpleNamespace(phone_code_hash='example')), sign_in=AsyncMock())
        self.client.session.save.return_value = 'fixture'
        self.account.client = Mock(return_value=self.client)
        self.start = dict(step='start',phone='+10000000',api='123',hash='a'*32)

    async def test_two_step_then_reset(self):
        a = self.account
        await a.login(self.start)
        self.assertEqual(a.status,'code')
        self.assertFalse(a.path.exists())
        self.client.sign_in.side_effect = [cloud.errors.SessionPasswordNeededError(request=None),
                                           SimpleNamespace(bot=False,id=12)]
        await a.login(dict(step='code',code='example'))
        self.assertEqual(a.status,'password')
        self.assertFalse(a.path.exists())
        await a.login(dict(step='password',password='fixture'))
        self.assertEqual((a.uid,a.status,a.pending),(12,'ready',None))
        self.assertEqual(self.client.disconnect.await_count,3)
        self.assertNotIn('phone',a.config)
        self.assertNotIn('password',a.config)
        await a.login(dict(step='reset'))
        self.assertEqual(a.status,'start')

    async def test_wrong_account_and_bot(self):
        self.account.uid = 12
        for user in [SimpleNamespace(bot=True,id=12),SimpleNamespace(bot=False,id=13)]:
            self.client.sign_in.return_value = user
            await self.account.login(self.start)
            with self.assertRaises(ValueError):
                await self.account.login(dict(step='code',code='fixture'))
            self.assertFalse(self.account.path.exists())

    async def test_reject_bad_input_before_connect(self):
        for bad in [dict(phone='invalid'),dict(api='0'),dict(hash='short')]:
            with self.assertRaises(ValueError):
                await self.account.login({**self.start,**bad})
        self.client.connect.assert_not_called()

    async def test_messages_and_client_parameters(self):
        for failure,expected in [
            (cloud.errors.FloodWaitError(request=None,capture=14),'14'),
            (cloud.errors.PhoneCodeInvalidError(request=None),'Код'),
            (cloud.errors.PasswordHashInvalidError(request=None),'пароль'),
            (cloud.errors.ApiIdInvalidError(request=None),'API ID'),
            (cloud.errors.PhoneNumberInvalidError(request=None),'номер'),
            (TimeoutError(),'соединения'),
            (ValueError('fixture'),'fixture'),
            (TypeError('sensitive'),'TypeError')]:
            self.assertIn(expected,cloud.fail(failure))
        with patch('cloud.TelegramClient') as construct:
            cloud.Cloud.client(self.account,dict(session='',api_id=1,api_hash='example'))
            self.assertFalse(construct.call_args.kwargs['receive_updates'])

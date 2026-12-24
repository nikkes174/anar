import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from fastapi import HTTPException, Response

from miniapp import auth


class TelegramAdminTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.settings = SimpleNamespace(admin_telegram_ids=(123,), secret_key='test-secret',
                                        admin_session_ttl_seconds=3600, session_cookie_secure=False)
        self.request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(settings=self.settings)), cookies={})
        self.user = SimpleNamespace(id=1, telegram_user_id=123, username='test', first_name='Test',
                                    last_name='', timezone='Europe/Moscow')
        self.admin = SimpleNamespace(id=2, telegram_user_id=123, is_active=True)
        self.session = Mock()
        self.session.execute = AsyncMock()
        self.session.scalar = AsyncMock(return_value=self.admin)
        self.session.get = AsyncMock(return_value=None)
        self.session.commit = AsyncMock()

    async def test_bootstrap_issues_admin_session_only_for_allowed_id(self):
        response = Response()
        with patch.object(auth, '_access_state', AsyncMock(return_value={} )):
            data = await auth.miniapp_bootstrap(self.request, response, self.user, self.session)
        self.assertTrue(data['is_admin'])
        self.assertIn('anar_core_admin_session=tg.', response.headers['set-cookie'])
        self.assertIsInstance(self.session.add.call_args.args[0], auth.AdminSession)

        self.user.telegram_user_id = 456
        self.session.reset_mock()
        response = Response()
        with patch.object(auth, '_access_state', AsyncMock(return_value={})):
            data = await auth.miniapp_bootstrap(self.request, response, self.user, self.session)
        self.assertFalse(data['is_admin'])
        self.assertNotIn('set-cookie', response.headers)
        self.session.execute.assert_not_awaited()

    async def test_admin_requires_matching_client_and_current_allowlist(self):
        self.request.cookies['anar_core_admin_session'] = 'tg.test-token'
        with patch.object(auth, 'current_client', AsyncMock(return_value=self.user)):
            self.assertIs(await auth.current_admin(self.request, self.session), self.admin)
            self.settings.admin_telegram_ids = ()
            with self.assertRaises(HTTPException) as revoked:
                await auth.current_admin(self.request, self.session)
            self.assertEqual(revoked.exception.status_code, 403)
            self.settings.admin_telegram_ids = (123,)
            self.user.telegram_user_id = 456
            with self.assertRaises(HTTPException):
                await auth.current_admin(self.request, self.session)

    async def test_password_session_cannot_access_admin(self):
        self.request.cookies['anar_core_admin_session'] = 'legacy-token'
        with self.assertRaises(HTTPException) as error:
            await auth.current_admin(self.request, self.session)
        self.assertEqual(error.exception.status_code, 401)
        self.session.scalar.assert_not_awaited()

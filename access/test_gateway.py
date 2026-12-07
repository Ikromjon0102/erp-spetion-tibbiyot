"""Hik DeviceGateway mijozi (2026-12-06): devIndex qo'shiladi, gateway xatolari to'g'ri tushuniladi.
Javoblar gateway V1.8.2 dan olingan haqiqiy ko'rinishda (sinov VM'ida tekshirilgan)."""
import json
from unittest import mock

from django.test import SimpleTestCase

from .gateway import GatewayAdmin, GatewayClient
from .hikvision import DeviceError

DEV = '80D3FEF5-2823-5548-B688-6678F1B1F215'


def resp(status, body):
    return mock.Mock(status_code=status, text=json.dumps(body), json=lambda: body)


OFFLINE = resp(403, {'errorCode': 805339143, 'errorMsg': 'The device is offline.', 'statusCode': 3,
                     'statusString': 'Device Error', 'subStatusCode': 'theDeviceIsOffline'})


class GatewayClientTests(SimpleTestCase):
    def setUp(self):
        self.c = GatewayClient('http://gw.local:8088/', 'admin', 'x', DEV)

    def test_dev_index_appended(self):
        ok = resp(200, {'UserInfoCount': {'userNumber': 5, 'bindFaceUserNumber': 4}})
        with mock.patch.object(self.c.s, 'request', return_value=ok) as req:
            self.assertEqual(self.c.user_count(), (5, 4))
        method, url = req.call_args[0][:2]
        self.assertEqual((method, url), ('GET', f'http://gw.local:8088/ISAPI/AccessControl/UserInfo/Count?format=json&devIndex={DEV}'))
        with mock.patch.object(self.c.s, 'request', return_value=resp(200, {})) as req:
            self.c.info()
        self.assertTrue(req.call_args[0][1].endswith(f'/ISAPI/System/deviceInfo?devIndex={DEV}'))

    def test_offline_is_connection_error_not_password(self):
        with mock.patch.object(self.c.s, 'request', return_value=OFFLINE):
            with self.assertRaises(DeviceError) as e:
                self.c.user_count()
        self.assertIn("ulanib bo'lmadi", str(e.exception))         # sync_device shu so'z bilan to'xtaydi

    def test_face_upload_is_multipart_binary(self):
        with mock.patch.object(self.c.s, 'request', return_value=resp(200, {'statusCode': 1})) as req:
            self.c.set_face('9001', b'\xff\xd8jpeg')
        kw = req.call_args_list[-1][1]
        self.assertIn('FaceImage', kw['files'])
        self.assertIn(f'devIndex={DEV}', req.call_args_list[-1][0][1])
        self.assertEqual(req.call_count, 1)                        # yangi yuz: hech narsa o'chirilmaydi
        meta = json.loads(kw['files']['FaceDataRecord'][1])
        self.assertEqual(meta, {'FaceInfo': {'employeeNo': '9001', 'faceLibType': 'blackFD'}})   # FPID — badJsonFormat
        self.assertEqual(kw['timeout'], 45)

    def test_existing_face_replaced(self):
        exist = resp(400, {'statusCode': 6, 'subStatusCode': 'deviceUserAlreadyExistFace'})
        ok = resp(200, {'statusCode': 1})
        with mock.patch.object(self.c.s, 'request', side_effect=[exist, ok, ok]) as req:
            self.c.set_face('9001', b'jpeg')
        method, url = req.call_args_list[1][0][:2]
        self.assertEqual(method, 'PUT')
        self.assertIn('/FDSearch/Delete?', url)
        self.assertEqual(json.loads(req.call_args_list[1][1]['data'])['FaceInfoDelCond']['EmployeeNoList'], [{'employeeNo': '9001'}])

    def test_failed_face_is_error_and_keeps_old(self):
        fail = resp(400, {'statusCode': 6, 'subStatusCode': 'urlDownloadFail'})
        with mock.patch.object(self.c.s, 'request', return_value=fail) as req:
            with self.assertRaisesMessage(DeviceError, 'urlDownloadFail'):
                self.c.set_face('9001', b'jpeg')
        self.assertEqual(req.call_count, 1)

    def test_delete_user_only_by_number(self):
        with mock.patch.object(self.c.s, 'request', return_value=resp(200, {'statusCode': 1})) as req:
            self.c.delete_user('9001')
        self.assertEqual(json.loads(req.call_args[1]['data']), {'UserInfoDetail': {
            'mode': 'byEmployeeNo', 'EmployeeNoList': [{'employeeNo': '9001'}]}})
        with mock.patch.object(self.c.s, 'request') as req:
            for bad in ('', None):
                with self.assertRaises(DeviceError):
                    self.c.delete_user(bad)
        req.assert_not_called()


class GatewayAdminTests(SimpleTestCase):
    def setUp(self):
        self.a = GatewayAdmin('http://gw.local:8088', 'admin', 'x')

    def test_add_isup_device(self):
        out = resp(200, {'DeviceOutList': [{'Device': {'EhomeParams': {'EhomeID': 'tibkirish01'}, 'devIndex': DEV,
                                                       'devName': 'Tibbiyot kirish 1', 'protocolType': 'ehomeV5', 'status': 'success'}}]})
        with mock.patch.object(self.a.client.s, 'request', return_value=out) as req:
            self.assertEqual(self.a.add_isup_device('tibkirish01', 'kalit', 'Tibbiyot kirish 1'), DEV)
        sent = json.loads(req.call_args[1]['data'])['DeviceInList'][0]['Device']
        self.assertEqual((sent['protocolType'], sent['devType'], sent['EhomeParams']['EhomeID']), ('ehomeV5', 'AccessControl', 'tibkirish01'))

    def test_add_fails_loudly(self):
        out = resp(200, {'DeviceOutList': [{'Device': {'status': 'fail', 'subStatusCode': 'deviceExist'}}]})
        with mock.patch.object(self.a.client.s, 'request', return_value=out):
            with self.assertRaisesMessage(DeviceError, 'deviceExist'):
                self.a.add_isup_device('tibkirish01', 'kalit')

    def test_devices(self):
        body = {'SearchResult': {'MatchList': [{'Device': {'EhomeParams': {'EhomeID': 'tibkirish01'}, 'devIndex': DEV,
                                                           'devName': 'Tibbiyot kirish 1', 'devStatus': 'offline', 'protocolType': 'ehomeV5'}}],
                                 'numOfMatches': 1, 'totalMatches': 1}}
        with mock.patch.object(self.a.client.s, 'request', return_value=resp(200, body)):
            self.assertEqual(self.a.devices(), [{'devIndex': DEV, 'name': 'Tibbiyot kirish 1', 'ehome_id': 'tibkirish01',
                                                 'online': False, 'protocol': 'ehomeV5'}])

    def test_bad_password(self):
        body = {'lockStatus': 'unlock', 'retryLoginTime': 6, 'statusCode': 401, 'statusString': 'Unauthorized',
                'subStatusCode': 'badAuthorization'}
        with mock.patch.object(self.a.client.s, 'request', return_value=resp(401, body)):
            with self.assertRaisesMessage(DeviceError, "Gateway logini yoki paroli noto'g'ri"):
                self.a.devices()

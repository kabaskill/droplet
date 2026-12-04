import unittest
from unittest.mock import patch

from backend.schedules import calendar, values


class ScheduleTests(unittest.TestCase):
    def test_defaults_poll_rivers_and_air_every_fifteen_minutes(self):
        with patch.dict('os.environ', {}, clear=True):
            self.assertTrue(calendar('dwd').endswith('11,15:30:00 Europe/Berlin'))
            self.assertIn(':00,15,30,45:00 ', calendar('pegelonline'))
            self.assertIn(':05,20,35,50:00 ', calendar('uba'))

    def test_fifteen_minute_and_weekday_override(self):
        with patch.dict('os.environ', {'DROPLET_DWD_SCHEDULE': '*/15 3-5 1-5'}):
            self.assertEqual('Mon,Tue,Wed,Thu,Fri *-*-* 03,04,05:00,15,30,45:00 Europe/Berlin', calendar('dwd'))

    def test_named_weekdays_and_stepped_start(self):
        with patch.dict('os.environ', {'DROPLET_DWD_SCHEDULE': '10/20 3 mon-fri'}):
            self.assertEqual('Mon,Tue,Wed,Thu,Fri *-*-* 03:10,30,50:00 Europe/Berlin', calendar('dwd'))

    def test_invalid_schedules_fail_before_installation(self):
        for field in ('60', '-1', '*/0', '20-10', 'abc'):
            with self.subTest(field=field), self.assertRaises(ValueError):
                values(field, 59)

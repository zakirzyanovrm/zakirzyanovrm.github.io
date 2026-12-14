"""Check production-only GA4 wiring without sending any analytics requests."""
import copy
import unittest
from unittest.mock import patch

import build


class AnalyticsBuildTests(unittest.TestCase):
    def setUp(self):
        config = copy.deepcopy(build.CONFIG)
        config['analytics'] = {'google_measurement_id': 'G-TEST123456'}
        self.config = config
        self.config_patch = patch.object(build, 'CONFIG', config)
        self.production_patch = patch.object(build, 'PRODUCTION', True)
        self.config_patch.start()
        self.production_patch.start()
        self.addCleanup(self.config_patch.stop)
        self.addCleanup(self.production_patch.stop)

    def page(self, path=''):
        return build.shell('Test page', 'Test description', '<h1>Test</h1>', path)

    def test_production_pages_use_consent_loader(self):
        for path in ('', 'publications/', 'papers/example/', '404.html'):
            with self.subTest(path=path):
                page = self.page(path)
                self.assertEqual(page.count('src="/assets/analytics.js"'), 1)
                self.assertIn('data-measurement-id="G-TEST123456"', page)
                self.assertIn('data-site-origin="https://zakirzyanovrm.github.io"', page)
                self.assertIn('id="analytics-consent"', page)
                self.assertIn('data-analytics-preferences hidden', page)
                self.assertNotIn('googletagmanager.com', page)

    def test_preview_omits_loader_and_controls(self):
        build.PRODUCTION = False
        page = self.page()
        self.assertNotIn('analytics.js', page)
        self.assertNotIn('analytics-consent', page)
        self.assertNotIn('data-analytics-preferences', page)

    def test_missing_or_empty_configuration_disables_analytics(self):
        for config in ({}, {'analytics': {}}, {'analytics': {'google_measurement_id': ''}}):
            with self.subTest(config=config), patch.object(build, 'CONFIG', config):
                self.assertEqual(build.analytics_script(), '')
                self.assertEqual(build.analytics_controls(), '')

    def test_invalid_ids_fail_before_rendering(self):
        for value in ('UA-12345-1', '123456789', 'G-', ' G-TEST123456', 'G-TEST" onload="alert(1)', None, 123):
            with self.subTest(value=value):
                self.config['analytics']['google_measurement_id'] = value
                with self.assertRaises(ValueError):
                    build.analytics_id()

    def test_project_base_path_keeps_correct_asset_and_origin(self):
        with patch.object(build, 'BASE', 'https://zakirzyanovrm.github.io/research'):
            self.assertIn('src="/research/assets/analytics.js"', build.analytics_script())
            self.assertIn('data-site-origin="https://zakirzyanovrm.github.io"', build.analytics_script())
            self.assertIn('href="/research/rights/#website-privacy"', build.analytics_controls())

    def test_privacy_text_matches_mode(self):
        for enabled in (True, False):
            with self.subTest(enabled=enabled), patch.object(build, 'PRODUCTION', enabled), patch.object(build, 'write') as write:
                build.rights()
                page = write.call_args.args[1]
                self.assertIn('id="website-privacy"', page)
                self.assertEqual('Google Analytics 4' in page, enabled)
                self.assertEqual('uses no analytics scripts' in page, not enabled)


if __name__ == '__main__':
    unittest.main()

"""Offline Lite regressions. Keep the outcome categorical and URL-specific."""
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills/rainmojo-so-lite/scripts'))
import page_analyzer as page
import robots_generator as robots
import scope_gate

BOT = 'OAI-SearchBot'
URL = 'https://example.test/news/post'


class RobotsTest(unittest.TestCase):
    def test_tie(self):
        for pair in [('Allow: /', 'Disallow: /'), ('Disallow: /', 'Allow: /')]:
            text = '\n'.join(['\ufeffUser-agent: oai-searchbot', 'User-agent: Googlebot', *pair])
            self.assertEqual(page.bot_statuses(text)[BOT], 'ALLOWED')
            self.assertEqual(robots.get_bot_status(robots.parse_robots(text)[0], BOT), 'ALLOWED')

    def analyze(self, status, text='', url=URL):
        resp = Mock(status_code=status, text=text)
        with patch.object(robots.requests, 'get', return_value=resp):
            gen = robots.fetch_robots(url)
        session = Mock()
        session.get.return_value = resp
        return page.check_crawler_access(session, url, '<p>x</p>', {}), gen

    def test_site_and_path(self):
        text = 'User-agent: *\nDisallow: /\nAllow: /news/*$'
        for path, allowed in [(URL, True), ('https://example.test/account',False)]:
            check, gen = self.analyze(200,text,path)
            self.assertEqual(check['verdict'], 'PASS' if allowed else 'FAIL')
            self.assertEqual(gen['ai_status'][BOT]['status'], 'PARTIAL')
            self.assertEqual(gen['ai_status'][BOT]['permission'], 'ALLOWED' if allowed else 'BLOCKED')
            self.assertNotIn('score', check)

    def test_unavailable(self):
        for code in [503,429,403]:
            check, gen = self.analyze(code)
            self.assertEqual(check['verdict'], 'COULD NOT VERIFY')
            self.assertIsNone(gen['exists'])
            self.assertNotIn('all bots can access', robots.format_analysis(gen))
            fetch = Mock(return_value=(code, {}, ''))
            result = scope_gate.run_gate(URL, fetch=fetch)
            self.assertFalse(result['scorable'])
            self.assertEqual(fetch.call_count, 1)
        self.assertEqual(self.analyze(404)[0]['verdict'], 'PASS')

    def test_timeout(self):
        with patch.object(robots.requests,'get',side_effect=robots.requests.Timeout()):
            result = robots.fetch_robots(URL)
        self.assertIsNone(result['exists'])
        self.assertEqual(result['policy'],'unknown')
        self.assertNotIn('all bots can access',robots.format_analysis(result))


class RobotsEncodingTest(unittest.TestCase):
    def test_plain_text_bom_without_charset(self):
        resp = robots.requests.Response()
        resp.status_code = 200
        resp.encoding = "ISO-8859-1"
        resp._content = "\ufeffUser-agent: *\nDisallow: /\n".encode()
        with patch.object(robots.requests, "get", return_value=resp):
            rules = robots.fetch_robots(URL)["rules"]
            _, text = robots.request_policy(robots.requests, URL, 1)
        for parsed in (rules, robots.parse_robots(text)[0]):
            self.assertEqual(robots.decide(parsed, "Googlebot", URL)["permission"], "BLOCKED")


if __name__ == '__main__':
    unittest.main()

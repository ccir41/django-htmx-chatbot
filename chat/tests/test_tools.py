"""chat/llm/tools: the web search tool (with `requests` faked) and the friendly labels."""
from unittest import mock

import requests
from django.test import SimpleTestCase, override_settings

from chat.llm.tools import search
from chat.llm.tools.labels import describe_call, extract_sources

from .helpers import fake_response

POST = 'chat.llm.tools.search.requests.post'


@override_settings(TAVILY_API_KEY='tvly-test')
class WebSearchTests(SimpleTestCase):
    def search(self, **args):
        return search.web_search.invoke({'query': 'django htmx', **args})

    @mock.patch(POST)
    def test_results_are_numbered_for_citing(self, post):
        post.return_value = fake_response(results=[
            {'title': 'htmx docs', 'url': 'https://htmx.org/docs/', 'content': 'High power tools for HTML'},
        ])
        text = self.search(max_results=50)
        self.assertEqual(text, '[1] htmx docs\nhttps://htmx.org/docs/\nHigh power tools for HTML')
        sent = post.call_args.kwargs
        self.assertEqual(sent['headers'], {'Authorization': 'Bearer tvly-test'})
        self.assertEqual(sent['json']['max_results'], 10)  # clamped to our limit
        self.assertEqual(extract_sources(text), [{'title': 'htmx docs', 'url': 'https://htmx.org/docs/'}])

    @override_settings(TAVILY_API_KEY='')
    def test_missing_key_is_a_clear_error(self):
        with self.assertRaisesMessage(search.WebSearchError, 'TAVILY_API_KEY is missing'):
            self.search()

    @mock.patch(POST, return_value=fake_response(status=401))
    def test_rejected_key(self, _):
        with self.assertRaisesMessage(search.WebSearchError, 'key was rejected'):
            self.search()

    @mock.patch(POST, side_effect=requests.Timeout())
    def test_network_problem(self, _):
        with self.assertRaisesMessage(search.WebSearchError, 'Timeout'):
            self.search()

    @mock.patch(POST, return_value=fake_response(results=[]))
    def test_no_results(self, _):
        self.assertIn('No results found', self.search())


class LabelTests(SimpleTestCase):
    def test_known_tool_labels(self):
        call = describe_call('get_current_datetime', {'timezone_name': 'Asia/Kathmandu'}, status='success')
        self.assertEqual((call['label'], call['detail']), ('Checked the date and time', 'Asia/Kathmandu'))
        self.assertEqual(describe_call('calculate', {'expression': '2+2'})['label'], 'Calculating')

    def test_unknown_tool_gets_a_readable_label(self):
        self.assertEqual(describe_call('search_web', {}, status='success')['label'], 'Used search web')

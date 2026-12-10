from django.test import SimpleTestCase

from chat.markdown import render_markdown


class MarkdownTests(SimpleTestCase):  # SimpleTestCase: no database needed
    def test_formats_markdown(self):
        self.assertIn('<strong>bold</strong>', render_markdown('**bold**'))

    def test_raw_html_is_escaped(self):
        html = render_markdown('<script>alert(1)</script>')
        self.assertNotIn('<script>', html)
        self.assertIn('&lt;script&gt;', html)

    def test_dangerous_links_and_images_are_neutralised(self):
        self.assertNotIn('javascript:', render_markdown('[x](javascript:alert)'))
        self.assertNotIn('<img', render_markdown('![alt](https://example.com/a.png)'))

    def test_links_open_in_new_tab(self):
        self.assertIn('target="_blank"', render_markdown('[x](https://example.com)'))

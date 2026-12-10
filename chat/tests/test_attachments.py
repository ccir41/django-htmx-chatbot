"""Uploading, sending, viewing and deleting attached files."""
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse

from chat.llm import history
from chat.models import ChatAttachment, ChatSession

from .helpers import ChatTestCase, png_file


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())  # don't write test uploads into the real media/
class AttachmentTests(ChatTestCase):
    upload_url = reverse('chat:upload')

    def upload(self, *files):
        return self.client.post(self.upload_url, {'files': list(files)})

    def test_upload_returns_removable_chip(self):
        response = self.upload(png_file())
        attachment = ChatAttachment.objects.get()
        self.assertEqual(attachment.mime_type, 'image/png')
        self.assertIsNone(attachment.chat_message)
        self.assertContains(response, f'name="attachment_ids" value="{attachment.pk}"')
        self.assertContains(response, 'hx-delete=')

    def test_content_is_checked_not_just_the_name(self):
        response = self.upload(SimpleUploadedFile('virus.png', b'MZ this is not an image'))
        self.assertContains(response, "doesn&#x27;t match its type")
        self.assertFalse(ChatAttachment.objects.exists())

    def test_unsupported_type_rejected(self):
        self.assertContains(self.upload(SimpleUploadedFile('run.exe', b'MZ')), 'not supported')

    def test_good_files_kept_when_one_is_bad(self):
        response = self.upload(png_file(), SimpleUploadedFile('run.exe', b'MZ'))
        self.assertEqual(ChatAttachment.objects.count(), 1)
        self.assertContains(response, 'run.exe')

    def test_send_links_attachment_and_sends_it_to_the_model(self):
        self.upload(png_file(), SimpleUploadedFile('notes.md', b'# Notes'))
        ids = list(ChatAttachment.objects.values_list('pk', flat=True))
        response = self.client.post(reverse('chat:send'), {'message': 'What is this?', 'attachment_ids': ids})
        self.assertContains(response, 'cat.png')  # chip shown in the user's bubble

        session = ChatSession.objects.get()
        self.assertFalse(ChatAttachment.objects.filter(chat_message__isnull=True).exists())
        question = history.build_context(session)[-1]
        *files, text = question.content  # files first, the question last
        self.assertEqual(text, {'type': 'text', 'text': 'What is this?'})
        self.assertEqual(sorted(block['type'] for block in files), ['image', 'text'])
        self.assertTrue(any('# Notes' in block.get('text', '') for block in files))

    def test_attachment_only_message_is_allowed(self):
        self.upload(png_file())
        response = self.client.post(reverse('chat:send'), {'attachment_ids': [ChatAttachment.objects.get().pk]})
        self.assertContains(response, 'sse-connect')

    def test_cannot_use_or_see_someone_elses_file(self):
        self.upload(png_file())
        attachment = ChatAttachment.objects.get()
        self.client.force_login(self.other_user())
        self.assertEqual(self.client.get(reverse('chat:attachment', args=[attachment.pk])).status_code, 404)
        response = self.client.post(reverse('chat:send'), {'message': 'hi', 'attachment_ids': [attachment.pk]})
        self.assertNotContains(response, 'cat.png')

    def test_delete_removes_unsent_file(self):
        self.upload(png_file())
        attachment = ChatAttachment.objects.get()
        response = self.client.delete(reverse('chat:attachment', args=[attachment.pk]))
        self.assertEqual(response.content, b'')
        self.assertFalse(ChatAttachment.objects.exists())

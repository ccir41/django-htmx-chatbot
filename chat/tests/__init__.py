"""Tests for the chat app. Run them with:  python manage.py test

Django finds every test_*.py file in this package. The real model is never
called: `mock.patch` swaps the LLM functions for small fakes during a test.
That keeps tests fast, free and repeatable.
"""

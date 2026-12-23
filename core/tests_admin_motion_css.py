"""Tokens de motion y reduced motion en eki_admin_unfold.css."""

from pathlib import Path

from django.test import SimpleTestCase

UNFOLD_CSS = Path('static/admin/css/eki_admin_unfold.css')


class AdminUnfoldMotionCssTests(SimpleTestCase):
    def test_tokens_y_prefers_reduced_motion(self):
        css = UNFOLD_CSS.read_text(encoding='utf-8')
        self.assertIn('--eki-motion-hover: 110ms', css)
        self.assertIn('--eki-motion-enter: 240ms', css)
        self.assertIn(
            '--eki-ease-productive: cubic-bezier(0.2, 0, 0.38, 0.9)',
            css,
        )
        self.assertIn(
            '--eki-ease-enter: cubic-bezier(0, 0, 0.38, 0.9)',
            css,
        )
        self.assertIn('prefers-reduced-motion: no-preference', css)
        self.assertIn('prefers-reduced-motion: reduce', css)
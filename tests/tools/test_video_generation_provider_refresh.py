"""``_resolve_active_provider`` rate-limits the forced plugin re-discovery.

``get_active_provider()`` returns None whenever ``video_gen.provider`` is unset and the number
of available backends is not exactly one. That is a steady state of a host, yet the resolver
treated every miss as "a plugin was installed after this session started" and forced a full
re-import of every plugin — on every tool-schema build, i.e. every new session (~5s with ~100
plugins). These tests pin the rate limit and keep the late-install case working.
"""

import time
import unittest
from unittest.mock import patch

import tools.video_generation_tool as vt


class _Registry:
    """Stand-in for ``agent.video_gen_registry`` whose active provider is whatever ``provider`` holds."""

    def __init__(self, provider=None):
        self.provider = provider

    def get_active_provider(self):
        return self.provider


class ProviderRefreshTests(unittest.TestCase):
    def setUp(self):
        vt._last_force_refresh = 0.0

    def _force_recorder(self, force_calls, on_force=None):
        def ensure_discovered(force=False):
            if force:
                force_calls.append(force)
                if on_force:
                    on_force()
        return ensure_discovered

    def test_steady_miss_forces_discovery_once_per_window(self):
        registry = _Registry(provider=None)
        force_calls = []
        ensure = self._force_recorder(force_calls)
        with patch.object(vt, "_discovered_registry", return_value=(registry, ensure)):
            for _ in range(5):
                self.assertIsNone(vt._resolve_active_provider())
        self.assertEqual(len(force_calls), 1)

    def test_refresh_runs_again_after_the_window_elapses(self):
        registry = _Registry(provider=None)
        force_calls = []
        ensure = self._force_recorder(force_calls)
        with patch.object(vt, "_discovered_registry", return_value=(registry, ensure)):
            vt._resolve_active_provider()
            vt._last_force_refresh = time.monotonic() - vt._FORCE_REFRESH_EVERY_S - 1
            vt._resolve_active_provider()
        self.assertEqual(len(force_calls), 2)

    def test_present_provider_never_forces_discovery(self):
        sentinel = object()
        force_calls = []
        ensure = self._force_recorder(force_calls)
        with patch.object(
            vt, "_discovered_registry", return_value=(_Registry(provider=sentinel), ensure)
        ):
            self.assertIs(vt._resolve_active_provider(), sentinel)
        self.assertEqual(force_calls, [])

    def test_forced_refresh_still_picks_up_a_late_provider(self):
        registry = _Registry(provider=None)
        force_calls = []
        ensure = self._force_recorder(force_calls, on_force=lambda: setattr(registry, "provider", "late"))
        with patch.object(vt, "_discovered_registry", return_value=(registry, ensure)):
            self.assertEqual(vt._resolve_active_provider(), "late")
            # Second call: the provider is present now, so no further forced discovery.
            self.assertEqual(vt._resolve_active_provider(), "late")
        self.assertEqual(len(force_calls), 1)


if __name__ == "__main__":
    unittest.main()

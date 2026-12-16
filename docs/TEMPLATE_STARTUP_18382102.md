# v1.8.38.2.10.2 — Template Manager Startup Hotfix

The initial classic catalog refresh called show_template before simple_publish existed. Move tooltip synchronization into sync_simple, which already guards the initial refresh and is called after Simple Mode construction. Both launcher and inspection catch import/constructor failures and show the exception class even when its message is empty. No catalog migration or relaxation of validation gates. QA batch locations unchanged.

Compilation and targeted tests run on Linux: 7 passed, 2 skipped (PySide6 unavailable). Windows GUI startup and real-document publish remain unverified. Release HOLD.

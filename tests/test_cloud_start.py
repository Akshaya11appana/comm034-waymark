"""Recreate cloud startup without requesting a token or connecting to Azure."""
import os
import subprocess
import sys
import unittest


class CloudImport(unittest.TestCase):
    def test_bindings_load_with_storage_enabled(self):
        env = dict(os.environ, WAY_CLIENT="00000000-0000-0000-0000-000000000000",
                   WAY_ACCOUNT="exampleonly", WAY_CRON="0 0 */8 * * *")
        program = """
from function_app import app, store
assert type(store).__name__ == 'Azure'
assert store.docs.table_name == 'RouteIndex'
assert store.db.blob_name == 'v1.sqlite.z'
assert {f.get_function_name() for f in app.get_functions()} == {'route','refresh'}
"""
        subprocess.run([sys.executable, "-c", program], env=env, check=True, timeout=45)

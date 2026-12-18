"""An ephemeral key shared only by temporary databases in this test process."""
from functools import partial
import base64
import secrets

from storage import Store

TestStore = partial(Store, encryption_key=base64.b64encode(secrets.token_bytes(32)).decode())

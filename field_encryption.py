"""Authenticated, row-bound encryption for sensitive SQLite columns."""
import base64
import json
import secrets

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


FIELDS = {
    'consultations': ('service', 'name', 'mobile', 'email', 'subject', 'details', 'notes'),
    'attachments': ('filename', 'content'),
    'dsr_requests': ('requester_ref', 'notes', 'extension_reason'),
}


class FieldEncryption:
    def __init__(self, encoded_key):
        try:
            key = base64.b64decode(encoded_key, validate=True)
        except (ValueError, TypeError):
            key = b''
        if len(key) != 32:
            raise ValueError('DATA_ENCRYPTION_KEY must encode 32 random bytes in Base64')
        self.cipher = AESGCM(key)

    @staticmethod
    def context(table, ident, column, parent):
        return json.dumps(['v1', table, ident, column, parent]).encode()

    def seal(self, table, ident, column, value, parent=None):
        nonce = secrets.token_bytes(12)
        data = value if column == 'content' else value.encode('utf-8')
        aad = self.context(table, ident, column, parent)
        return nonce + self.cipher.encrypt(nonce, data, aad)

    def open_row(self, table, row):
        result = dict(row)
        for field in FIELDS[table]:
            aad = self.context(table, row['id'], field, result.get('consultation_id'))
            blob = row[field]
            data = self.cipher.decrypt(blob[:12], blob[12:], aad)
            result[field] = data if field == 'content' else data.decode('utf-8')
        return result

    def initialize(self, conn):
        # Called within BEGIN IMMEDIATE. Publish the verifier and rewrite all
        # legacy rows in one commit so a failed upgrade can be retried safely.
        conn.execute('CREATE TABLE IF NOT EXISTS encryption_v1 (verifier BLOB NOT NULL)')
        check = conn.execute('SELECT verifier FROM encryption_v1').fetchone()
        if check:
            blob = check[0]
            self.cipher.decrypt(blob[:12], blob[12:], b'key-check-v1')
            return

        for table, fields in FIELDS.items():
            # Only fixed identifiers from FIELDS enter SQL. Keep large files
            # out of memory until their individual update.
            assignments = ', '.join(f'{field}=?' for field in fields)
            ids = conn.execute(f'SELECT id FROM {table}').fetchall()
            for (ident,) in ids:
                row = dict(conn.execute(f'SELECT * FROM {table} WHERE id=?', (ident,)).fetchone())
                values = [self.seal(table, ident, field, row[field], row.get('consultation_id'))
                          for field in fields]
                conn.execute(f'UPDATE {table} SET {assignments} WHERE id=?', (*values, ident))
        nonce = secrets.token_bytes(12)
        check = nonce + self.cipher.encrypt(nonce, b'', b'key-check-v1')
        conn.execute('INSERT INTO encryption_v1 VALUES (?)', (check,))

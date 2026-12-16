"""Record identifiers and machine details, without recording credentials."""
import hashlib
import json
import platform
import subprocess
import sys
from urllib.request import urlopen


def digest_text(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def image_id(image):
    try:
        p = subprocess.run(['docker', 'image', 'inspect', image, '--format', '{{.Id}}'],
                           capture_output=True, text=True, timeout=10, check=True)
        return {'id': p.stdout.strip(), 'error': None}
    except (OSError, subprocess.SubprocessError) as error:
        return {'id': None, 'error': str(error)}


def model_id(host, model, timeout=5):
    try:
        with urlopen(host.rstrip('/') + '/api/tags', timeout=timeout) as response:
            models = json.load(response).get('models', [])
        aliases = {model, model + ':latest'} if ':' not in model else {model}
        for entry in models:
            if entry.get('name') in aliases or entry.get('model') in aliases:
                return {'name': entry.get('name'), 'digest': entry.get('digest'), 'error': None}
        return {'name': model, 'digest': None, 'error': 'Model not found in Ollama tags'}
    except (OSError, ValueError, KeyError) as error:
        return {'name': model, 'digest': None, 'error': str(error)}


def machine():
    return {'system': platform.system(), 'release': platform.release(),
            'machine': platform.machine(), 'processor': platform.processor(),
            'python': sys.version.split()[0]}

"""Fish Audio TTS. tts(text, voice_id, out_mp3, speed, temperature, top_p, model).
The API key comes from the FISH_AUDIO_API_KEY environment variable or a .env file in the kit folder."""
import os, json, urllib.request, urllib.error

K = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def api_key():
    k = os.environ.get('FISH_AUDIO_API_KEY', '').strip()
    if not k:
        env = os.path.join(K, '.env')
        if os.path.exists(env):
            for line in open(env, encoding='utf8'):
                line = line.strip()
                if line.startswith('FISH_AUDIO_API_KEY='):
                    k = line.split('=', 1)[1].strip().strip('"').strip("'")
    if not k:
        raise RuntimeError('No Fish Audio key. Copy .env.example to .env and paste your key after FISH_AUDIO_API_KEY= '
                           '(get one at https://fish.audio -> API keys).')
    return k


def tts(text, vid, out, speed=1.0, temperature=1.0, top_p=0.85, model='s2.1-pro'):
    if not vid:
        raise RuntimeError('No voice picked. Put your Fish voice id in voice.json ("voice": "...").')
    p = {"text": text, "format": "mp3", "reference_id": vid, "temperature": temperature, "top_p": top_p,
         "prosody": {"speed": speed}, "latency": "normal", "mp3_bitrate": 192}
    r = urllib.request.Request('https://api.fish.audio/v1/tts', data=json.dumps(p).encode(), method='POST',
                               headers={'content-type': 'application/json', 'authorization': 'Bearer ' + api_key(), 'model': model})
    try:
        data = urllib.request.urlopen(r, timeout=240).read()
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'Fish Audio said {e.code}: {e.read()[:300]!r} (check the key, the voice id and your credit)')
    open(out, 'wb').write(data)
    return out

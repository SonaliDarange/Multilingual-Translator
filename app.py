from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
import speech_recognition as sr
from googletrans import Translator
from gtts import gTTS
from pydub import AudioSegment
import os
import tempfile
import base64
import ssl
import requests
import io

app = Flask(__name__)
CORS(app)

# ----------------- Configure FFmpeg for pydub -----------------
AudioSegment.converter = r"C:\Users\user\Documents\Downloads\ffmpeg-8.0-essentials_build\ffmpeg-8.0-essentials_build\bin\ffmpeg.exe"
AudioSegment.ffmpeg = r"C:\Users\user\Documents\Downloads\ffmpeg-8.0-essentials_build\ffmpeg-8.0-essentials_build\bin\ffplay.exe"
AudioSegment.ffprobe = r"C:\Users\user\Documents\Downloads\ffmpeg-8.0-essentials_build\ffmpeg-8.0-essentials_build\bin\ffprobe.exe"

# Supported Indian languages
INDIAN_LANGUAGES = {
    'hi': 'Hindi',
    'en': 'English',
    'bn': 'Bengali',
    'te': 'Telugu',
    'mr': 'Marathi',
    'ta': 'Tamil',
    'ur': 'Urdu',
    'gu': 'Gujarati',
    'kn': 'Kannada',
    'ml': 'Malayalam',
    'pa': 'Punjabi',
    'or': 'Odia',
    'as': 'Assamese'
}

# gTTS supported languages (speech output)
SUPPORTED_TTS_LANGUAGES = {
    'en': 'English',
    'hi': 'Hindi',
    'bn': 'Bengali',
    'te': 'Telugu',
    'mr': 'Marathi',
    'ta': 'Tamil',
    'ur': 'Urdu',
    'gu': 'Gujarati',
    'kn': 'Kannada',
    'ml': 'Malayalam',
    'pa': 'Punjabi'
}

# Fix SSL issues for googletrans
ssl._create_default_https_context = ssl._create_unverified_context
translator = Translator()


@app.route('/')
def index():
    return render_template('index.html', languages=INDIAN_LANGUAGES)


# ---------- SPEECH TO TEXT ----------
@app.route('/speech-to-text', methods=['POST'])
def speech_to_text():
    try:
        if 'audio' not in request.files:
            return jsonify({'error': 'No audio file provided'}), 400

        audio_file = request.files['audio']
        lang = request.form.get('lang', 'en-IN')

        # Save uploaded audio as temporary .webm file
        with tempfile.NamedTemporaryFile(delete=False, suffix=".webm") as temp_webm:
            audio_file.save(temp_webm.name)
            webm_path = temp_webm.name

        # Convert webm → wav using pydub
        wav_path = webm_path.replace(".webm", ".wav")
        try:
            AudioSegment.from_file(webm_path, format="webm").export(wav_path, format="wav")
        except Exception as e:
            return jsonify({'error': f'Error converting audio: {str(e)}'}), 500

        # Recognize with SpeechRecognition
        recognizer = sr.Recognizer()
        with sr.AudioFile(wav_path) as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.5)
            audio_data = recognizer.record(source)
            text = recognizer.recognize_google(audio_data, language=lang)

        # Clean up
        os.remove(webm_path)
        os.remove(wav_path)

        return jsonify({'text': text})

    except sr.UnknownValueError:
        return jsonify({'error': 'Could not understand audio. Please speak clearly.'}), 400
    except sr.RequestError as e:
        return jsonify({'error': f'Speech recognition service error: {e}'}), 500
    except Exception as e:
        return jsonify({'error': f'Unexpected error: {str(e)}'}), 500


# ---------- TEXT TRANSLATION + TTS ----------
@app.route('/translate', methods=['POST'])
def translate_text():
    try:
        data = request.json
        text = data.get('text', '')
        source_lang = data.get('source_lang', 'auto')
        target_lang = data.get('target_lang', 'en')

        if not text:
            return jsonify({'error': 'No text provided'}), 400

        # Translate text
        if source_lang == 'auto':
            translation = translator.translate(text, dest=target_lang)
        else:
            translation = translator.translate(text, src=source_lang, dest=target_lang)

        translated_text = translation.text

        # Generate TTS only if supported
        audio_base64 = None
        if target_lang in SUPPORTED_TTS_LANGUAGES:
            try:
                tts = gTTS(text=translated_text, lang=target_lang, slow=False)
                audio_bytes = io.BytesIO()
                tts.write_to_fp(audio_bytes)
                audio_bytes.seek(0)
                audio_base64 = base64.b64encode(audio_bytes.read()).decode('utf-8')
            except Exception as e:
                print(f"[WARN] Could not generate TTS audio: {e}")
                audio_base64 = None

        return jsonify({
            'original_text': text,
            'translated_text': translated_text,
            'source_lang': translation.src,
            'target_lang': target_lang,
            'audio': audio_base64
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ---------- FALLBACK TRANSLATION ----------
@app.route('/translate-alt', methods=['POST'])
def translate_text_alt():
    try:
        data = request.json
        text = data.get('text', '')
        source_lang = data.get('source_lang', 'auto')
        target_lang = data.get('target_lang', 'en')

        if not text:
            return jsonify({'error': 'No text provided'}), 400

        url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl={source_lang}&tl={target_lang}&dt=t&q={text}"
        response = requests.get(url)

        if response.status_code == 200:
            translated_text = response.json()[0][0][0]
            return jsonify({
                'original_text': text,
                'translated_text': translated_text,
                'source_lang': source_lang,
                'target_lang': target_lang,
                'audio': None,
                'warning': 'Translation completed without audio (fallback mode)'
            })
        else:
            return jsonify({'error': 'Translation service unavailable'}), 500

    except Exception as e:
        return jsonify({'error': str(e)}), 500


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)

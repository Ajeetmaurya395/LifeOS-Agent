import os
import json
import random
import numpy as np
import librosa
import requests
from pydub import AudioSegment
from groq import Groq

# --- CONFIGURATION ---
GROQ_KEY = os.getenv("GROQ_API_KEY")
INDEX_DIR = os.path.expanduser("~/LifeOS/Lab/IndieBeatMaker/samples_indexed")
OUTPUT_DIR = os.path.expanduser("~/LifeOS/Lab/IndieBeatMaker/output")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# --- 1. THE AI BRAIN ---

class MusicBrain:
    def __init__(self, provider="groq"):
        if not GROQ_KEY:
            raise ValueError("🚨 GROQ_API_KEY not found in environment variables!")
        self.client = Groq(api_key=GROQ_KEY)
        self.system_prompt = (
            "You are a professional music producer. Respond ONLY with a JSON object: "
            "{ 'bpm': int, 'key': 'string', 'swing': float, 'keywords': ['list', 'of', '3', 'words'], "
            "'patterns': { 'kick': [indices 0-15], 'snare': [indices 0-15], 'hat': [indices 0-15] } }"
        )

    def generate_logic(self, user_prompt):
        print(f"🧠 AI is designing logic for: '{user_prompt}'")
        completion = self.client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            response_format={"type": "json_object"}
        )
        return json.loads(completion.choices[0].message.content)

# --- 2. SAMPLE RETRIEVAL ---

def get_smart_sample(category):
    """Finds a sample on your SSD based on the category/keyword."""
    cat_path = os.path.join(INDEX_DIR, category)
    # Fallback if specific category folder doesn't exist
    if not os.path.exists(cat_path):
        # Try to find any file in the index that matches the name
        all_samples = []
        for root, _, files in os.walk(INDEX_DIR):
            for f in files:
                if f.endswith(".wav") and category.lower() in f.lower():
                    all_samples.append(os.path.join(root, f))
        return AudioSegment.from_file(random.choice(all_samples)) if all_samples else None
    
    files = [f for f in os.listdir(cat_path) if f.endswith(".wav")]
    if not files: return None
    return AudioSegment.from_file(os.path.join(cat_path, random.choice(files))).normalize()

# --- 3. FX & DYNAMICS ---

def apply_sidechain(melody_seg, kick_pos, kick_duration_ms):
    reduction = 12
    # Ensure we don't go out of bounds
    end_pos = min(kick_pos + kick_duration_ms, len(melody_seg))
    dip = melody_seg[kick_pos : end_pos] - reduction
    return melody_seg.overlay(dip.fade_in(20).fade_out(20), position=kick_pos)

def apply_transition(track, pos, snare, ms_per_step):
    fill = AudioSegment.silent(duration=ms_per_step * 4)
    if snare:
        for i in range(4):
            fill = fill.overlay(snare - (6 - i*2), position=i * ms_per_step)
    
    samples = np.random.uniform(-1, 1, int(44100 * (ms_per_step * 4 / 1000.0)))
    envelope = np.linspace(0, 1, len(samples))
    audio_data = (samples * envelope * (2**15 - 1) * 0.08).astype(np.int16)
    riser = AudioSegment(audio_data.tobytes(), frame_rate=44100, sample_width=2, channels=1)
    
    return track.overlay(fill, position=pos).overlay(riser.fade_out(100) - 20, position=pos)

# --- 4. PRODUCTION ENGINE ---

def create_masterpiece(user_request):
    brain = MusicBrain(provider="groq")
    logic = brain.generate_logic(user_request)
    
    bpm = logic["bpm"]
    ms_per_step = (60000 / bpm) / 4
    total_ms = 120000
    
    melody_track = AudioSegment.silent(duration=total_ms)
    drum_track = AudioSegment.silent(duration=total_ms)

    sections = [
        {"start": 0, "end": 15000, "energy": 0.3},
        {"start": 15000, "end": 60000, "energy": 0.7},
        {"start": 60000, "end": 90000, "energy": 1.0},
        {"start": 90000, "end": 120000, "energy": 0.4}
    ]

    kick = get_smart_sample("kick")
    snare = get_smart_sample("snare")
    hat = get_smart_sample("hat")
    melody_sample = get_smart_sample(random.choice(logic["keywords"]))

    print(f"🔥 Rendering {bpm} BPM beat in key: {logic['key']}")

    for idx, sec in enumerate(sections):
        steps = int((sec["end"] - sec["start"]) / ms_per_step)
        for i in range(steps):
            pos = sec["start"] + (i * ms_per_step)
            
            if (i >= steps - 4) and (idx < len(sections) - 1):
                if i % 4 == 0: drum_track = apply_transition(drum_track, pos, snare, ms_per_step)
                continue

            step_idx = i % 16
            if melody_sample and i % 64 == 0:
                melody_track = melody_track.overlay(melody_sample - 10, position=pos)

            if sec["energy"] > 0.4:
                if step_idx in logic["patterns"]["kick"] and kick:
                    drum_track = drum_track.overlay(kick + 2, position=pos)
                    melody_track = apply_sidechain(melody_track, int(pos), len(kick))
                if step_idx in logic["patterns"]["snare"] and snare:
                    drum_track = drum_track.overlay(snare, position=pos)
            
            if step_idx in logic["patterns"]["hat"] and hat and random.random() < sec["energy"]:
                drum_track = drum_track.overlay(hat - 15, position=pos)

    final_mix = melody_track.overlay(drum_track)
    out_file = os.path.join(OUTPUT_DIR, "jarvis_final_beat.wav")
    final_mix.export(out_file, format="wav")
    print(f"✅ Exported to: {out_file}")

if __name__ == "__main__":
    create_masterpiece("A soulful Bollywood Lofi beat with heavy sidechain pumping and rain textures")

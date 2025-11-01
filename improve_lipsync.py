#!/usr/bin/env python3
"""
Improve Multitalk lip-sync quality by adjusting audio processing parameters.
"""

import os
import librosa
import soundfile as sf
import numpy as np

def improve_lipsync_audio(audio_path, output_path=None, target_sr=16000):
    """
    Process audio for better lip-sync with Multitalk model.
    
    Args:
        audio_path: Input audio file
        output_path: Output processed audio file
        target_sr: Target sample rate (16000 for Multitalk)
    """
    if output_path is None:
        name, ext = os.path.splitext(audio_path)
        output_path = f"{name}_processed{ext}"
    
    # Load and process audio
    audio, sr = librosa.load(audio_path, sr=target_sr)
    
    # Normalize audio levels
    audio = librosa.util.normalize(audio)
    
    # Apply slight pre-emphasis for better consonant detection
    audio = np.append(audio[0], audio[1:] - 0.97 * audio[:-1])
    
    # Save processed audio
    sf.write(output_path, audio, target_sr)
    return output_path

def patch_multitalk_audio_processing():
    """
    Patch multitalk.py to improve lip-sync quality.
    """
    patch_code = '''
# Add to multitalk.py after line 32 (after loudness_norm function)

def enhance_audio_for_lipsync(audio_array, sr=16000):
    """Enhance audio for better lip-sync detection"""
    import librosa
    
    # Normalize audio
    audio_array = librosa.util.normalize(audio_array)
    
    # Pre-emphasis filter for better consonant detection
    audio_array = np.append(audio_array[0], audio_array[1:] - 0.97 * audio_array[:-1])
    
    # Slight high-pass filter to emphasize speech frequencies
    from scipy.signal import butter, filtfilt
    nyquist = sr / 2
    low_cutoff = 80 / nyquist  # Remove very low frequencies
    b, a = butter(2, low_cutoff, btype='high')
    audio_array = filtfilt(b, a, audio_array)
    
    return audio_array

# Modify audio_prepare_single function (around line 75)
def audio_prepare_single(audio_path, sample_rate=16000, duration=0):
    ext = os.path.splitext(audio_path)[1].lower()
    if ext in ['.mp4', '.mov', '.avi', '.mkv']:
        human_speech_array = extract_audio_from_video(audio_path, sample_rate)
    else:
        human_speech_array, sr = librosa.load(audio_path, duration=duration, sr=sample_rate)
        human_speech_array = loudness_norm(human_speech_array, sr)
    
    # Apply enhancement for better lip-sync
    human_speech_array = enhance_audio_for_lipsync(human_speech_array, sample_rate)
    
    return human_speech_array
'''
    return patch_code

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python improve_lipsync.py <audio_path> [output_path]")
        sys.exit(1)
    
    audio_path = sys.argv[1]
    output_path = sys.argv[2] if len(sys.argv) > 2 else None
    
    try:
        result = improve_lipsync_audio(audio_path, output_path)
        print(f"Processed audio saved to: {result}")
        print("Use this processed audio with Multitalk for better lip-sync quality.")
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)
#!/usr/bin/env python3
"""
Fix for Multitalk model video output missing audio issue.
This script ensures that the generated video includes the audio track.
"""

import os
import subprocess
import tempfile
from pathlib import Path

def fix_multitalk_video_audio(video_path, audio_path, output_path=None, fps=25):
    """
    Fix multitalk video by properly combining it with audio.
    
    Args:
        video_path (str): Path to the generated video file (without audio)
        audio_path (str): Path to the audio file to combine
        output_path (str): Output path for the fixed video (optional)
        fps (int): Frame rate of the video
    
    Returns:
        str: Path to the fixed video file
    """
    
    if not os.path.exists(video_path):
        raise FileNotFoundError(f"Video file not found: {video_path}")
    
    if not os.path.exists(audio_path):
        raise FileNotFoundError(f"Audio file not found: {audio_path}")
    
    # Generate output path if not provided
    if output_path is None:
        video_dir = os.path.dirname(video_path)
        video_name = Path(video_path).stem
        output_path = os.path.join(video_dir, f"{video_name}_with_audio.mp4")
    
    # Create temporary files for processing
    with tempfile.NamedTemporaryFile(suffix='.mp4', delete=False) as temp_video:
        temp_video_path = temp_video.name
    
    try:
        # Step 1: Re-encode video to ensure compatibility
        print("Re-encoding video for compatibility...")
        ffmpeg_reencode = [
            "ffmpeg", "-y", "-i", video_path,
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-pix_fmt", "yuv420p", "-r", str(fps),
            temp_video_path
        ]
        subprocess.run(ffmpeg_reencode, check=True, capture_output=True)
        
        # Step 2: Combine video with audio
        print("Combining video with audio...")
        ffmpeg_combine = [
            "ffmpeg", "-y",
            "-i", temp_video_path,
            "-i", audio_path,
            "-c:v", "copy",  # Copy video stream as-is
            "-c:a", "aac",   # Encode audio as AAC
            "-b:a", "128k",  # Audio bitrate
            "-shortest",     # Match shortest stream duration
            output_path
        ]
        subprocess.run(ffmpeg_combine, check=True, capture_output=True)
        
        print(f"Fixed video saved to: {output_path}")
        return output_path
        
    except subprocess.CalledProcessError as e:
        print(f"FFmpeg error: {e}")
        print(f"Command that failed: {' '.join(e.cmd)}")
        if e.stderr:
            print(f"Error output: {e.stderr.decode()}")
        raise
    
    finally:
        # Clean up temporary file
        if os.path.exists(temp_video_path):
            os.unlink(temp_video_path)

def patch_multitalk_save_function():
    """
    Patch the save_video_ffmpeg function to ensure audio is properly included.
    This modifies the function in multitalk_utils.py
    """
    
    # Enhanced save function that ensures audio is included
    enhanced_save_code = '''
def save_video_ffmpeg_enhanced(gen_video_samples, save_path, vocal_audio_list, fps=25, quality=5, high_quality_save=False):
    """Enhanced version that ensures audio is properly included in output"""
    
    def save_video(frames, save_path, fps, quality=9, ffmpeg_params=None):
        writer = imageio.get_writer(
            save_path, fps=fps, quality=quality, ffmpeg_params=ffmpeg_params
        )
        for frame in tqdm(frames, desc="Saving video"):
            frame = np.array(frame)
            writer.append_data(frame)
        writer.close()
    
    save_path_tmp = save_path + "-temp.mp4"
    
    if high_quality_save:
        cache_video(
            tensor=gen_video_samples.unsqueeze(0),
            save_file=save_path_tmp,
            fps=fps,
            nrow=1,
            normalize=True,
            value_range=(-1, 1)
        )
    else:
        video_audio = (gen_video_samples+1)/2  # C T H W
        video_audio = video_audio.permute(1, 2, 3, 0).cpu().numpy()
        video_audio = np.clip(video_audio * 255, 0, 255).astype(np.uint8)  # to [0, 255]
        save_video(video_audio, save_path_tmp, fps=fps, quality=quality)

    # Get video duration
    _, T, _, _ = gen_video_samples.shape
    duration = T / fps
    
    # Prepare audio file
    if vocal_audio_list and len(vocal_audio_list) > 0 and os.path.exists(vocal_audio_list[0]):
        save_path_crop_audio = save_path + "-cropaudio.wav"
        
        # Crop audio to match video duration
        crop_audio_command = [
            "ffmpeg", "-y",
            "-i", vocal_audio_list[0],
            "-t", f'{duration}',
            "-c:a", "pcm_s16le",  # Ensure compatible audio format
            save_path_crop_audio,
        ]
        subprocess.run(crop_audio_command, check=True)
        
        # Combine video and audio with enhanced settings
        save_path_final = save_path + ".mp4"
        
        if high_quality_save:
            final_command = [
                "ffmpeg", "-y",
                "-i", save_path_tmp,
                "-i", save_path_crop_audio,
                "-c:v", "libx264",
                "-crf", "0",
                "-preset", "veryslow",
                "-c:a", "aac",
                "-b:a", "128k",  # Explicit audio bitrate
                "-ar", "44100",  # Audio sample rate
                "-shortest",
                save_path_final,
            ]
        else:
            final_command = [
                "ffmpeg", "-y",
                "-i", save_path_tmp,
                "-i", save_path_crop_audio,
                "-c:v", "libx264",
                "-c:a", "aac",
                "-b:a", "128k",  # Explicit audio bitrate
                "-ar", "44100",  # Audio sample rate
                "-shortest",
                save_path_final,
            ]
        
        try:
            subprocess.run(final_command, check=True)
            print(f"Video with audio saved successfully: {save_path_final}")
        except subprocess.CalledProcessError as e:
            print(f"Error combining video and audio: {e}")
            # Fallback: save video without audio
            os.rename(save_path_tmp, save_path_final)
            print(f"Saved video without audio: {save_path_final}")
        
        # Clean up temporary files
        for temp_file in [save_path_tmp, save_path_crop_audio]:
            if os.path.exists(temp_file):
                os.remove(temp_file)
    else:
        # No audio to combine, just rename the video file
        save_path_final = save_path + ".mp4"
        os.rename(save_path_tmp, save_path_final)
        print(f"Video saved without audio: {save_path_final}")
'''
    
    return enhanced_save_code

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 3:
        print("Usage: python fix_multitalk_audio.py <video_path> <audio_path> [output_path]")
        print("Example: python fix_multitalk_audio.py output_video.mp4 audio_source.wav fixed_video.mp4")
        sys.exit(1)
    
    video_path = sys.argv[1]
    audio_path = sys.argv[2]
    output_path = sys.argv[3] if len(sys.argv) > 3 else None
    
    try:
        result = fix_multitalk_video_audio(video_path, audio_path, output_path)
        print(f"Success! Fixed video saved to: {result}")
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)
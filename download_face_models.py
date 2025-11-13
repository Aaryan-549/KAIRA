"""
Download required dlib face recognition models
"""
import os
import urllib.request
import bz2
import shutil
from pathlib import Path

print("=" * 70)
print("📥 DOWNLOADING FACE RECOGNITION MODELS")
print("=" * 70)

# Create models directory
models_dir = Path("face_reco/models")
models_dir.mkdir(parents=True, exist_ok=True)

# Model URLs
MODELS = {
    "shape_predictor_68_face_landmarks.dat": {
        "url": "http://dlib.net/files/shape_predictor_68_face_landmarks.dat.bz2",
        "compressed": True
    },
    "dlib_face_recognition_resnet_model_v1.dat": {
        "url": "http://dlib.net/files/dlib_face_recognition_resnet_model_v1.dat.bz2",
        "compressed": True
    }
}

def download_file(url, dest_path):
    """Download file with progress"""
    print(f"\n📦 Downloading {os.path.basename(dest_path)}...")
    print(f"   URL: {url}")
    
    def report_progress(block_num, block_size, total_size):
        downloaded = block_num * block_size
        percent = min(100, (downloaded / total_size) * 100)
        mb_downloaded = downloaded / (1024 * 1024)
        mb_total = total_size / (1024 * 1024)
        print(f"   Progress: {percent:.1f}% ({mb_downloaded:.1f}/{mb_total:.1f} MB)", end='\r')
    
    urllib.request.urlretrieve(url, dest_path, report_progress)
    print()  # New line after progress
    print(f"✅ Downloaded: {dest_path}")

def decompress_bz2(bz2_path, output_path):
    """Decompress .bz2 file"""
    print(f"\n📂 Decompressing {os.path.basename(bz2_path)}...")
    with bz2.open(bz2_path, 'rb') as source, open(output_path, 'wb') as dest:
        shutil.copyfileobj(source, dest)
    print(f"✅ Decompressed: {output_path}")
    
    # Remove compressed file
    os.remove(bz2_path)
    print(f"🗑️  Removed: {bz2_path}")

def main():
    for model_name, info in MODELS.items():
        model_path = models_dir / model_name
        
        # Check if already exists
        if model_path.exists():
            print(f"\n✓ {model_name} already exists, skipping...")
            continue
        
        # Download
        if info["compressed"]:
            compressed_path = models_dir / f"{model_name}.bz2"
            download_file(info["url"], str(compressed_path))
            decompress_bz2(str(compressed_path), str(model_path))
        else:
            download_file(info["url"], str(model_path))
    
    print("\n" + "=" * 70)
    print("✅ ALL MODELS DOWNLOADED SUCCESSFULLY")
    print("=" * 70)
    print("\nModels installed in:", models_dir.absolute())
    print("\nYou can now run KAIRA with face recognition enabled!")
    print("Run: python launch_kaira.py")

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\n❌ Error: {e}")
        print("\nIf download fails, you can manually download from:")
        print("  1. http://dlib.net/files/shape_predictor_68_face_landmarks.dat.bz2")
        print("  2. http://dlib.net/files/dlib_face_recognition_resnet_model_v1.dat.bz2")
        print(f"\nExtract and place them in: {Path('face_reco/models').absolute()}")

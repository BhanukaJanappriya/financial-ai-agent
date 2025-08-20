# install.py
import subprocess
import sys

def install_requirements():
    """Install required packages"""
    requirements = [
        'requests',
        'pandas',
        'yfinance',
        'ollama',
        'reportlab',
        'numpy',
        'matplotlib'
    ]
    
    for package in requirements:
        try:
            subprocess.check_call([sys.executable, '-m', 'pip', 'install', package])
            print(f"✓ Installed {package}")
        except subprocess.CalledProcessError:
            print(f"✗ Failed to install {package}")

if __name__ == "__main__":
    print("Installing required packages...")
    install_requirements()
    print("Installation complete!")
